import json
import logging
import os
import secrets
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from fastapi import FastAPI, APIRouter, HTTPException, Response, Depends
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

from geometry import cumulative_miles, project_point
from map_layout import build_page, compute_pages
from overpass_client import geocode, revgeocode, revgeocode_road
from pdf_render import render_book, render_pdf
from book_render import render_book_pdf
from places import find_places, find_places_in_area
from area_builder import AreaError, build_area, locate_in_area
from area_render import render_area_pdf
import region_cache
from route_builder import BuildError, build_route
from db_conn import get_client_db
from auth import auth_router, get_current_user, seed_creator

client, db = get_client_db()

APP_VERSION = "1.23.0"

app = FastAPI(title="Linear Guide Map Creator")
api = APIRouter(prefix="/api")
app.include_router(auth_router)


@app.on_event("startup")
def _seed_auth():
    try:
        seed_creator()
    except Exception:
        logging.getLogger(__name__).exception("creator seed failed")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Toggles(BaseModel):
    mile_markers: bool = True
    speed_limits: bool = True
    intersections: bool = True
    major_only: bool = False
    streams: bool = True
    assets: bool = True
    elevation: bool = True
    compass: bool = True


class Settings(BaseModel):
    orientation: str = "landscape"
    page_size: str = "letter"
    max_pages: int = 2
    include_cover: bool = True
    theme: str = "classic"
    legend_note: str = ""
    page_notes: dict = {}
    view_mode: str = "schematic"
    smoothing: int = 40
    grade_threshold: float = 5.0
    mile_step: str = "auto"
    attached_area_ids: List[str] = []
    area_title: str = ""
    area_subtitle: str = ""
    custom_theme: dict = {}
    font: str = "sans"
    zoom_boxes: List[dict] = []
    toggles: Toggles = Toggles()


class Point(BaseModel):
    lat: float
    lon: float


class BuildRequest(BaseModel):
    region: str
    road_name: str
    start_landmark: Optional[str] = None
    end_landmark: Optional[str] = None
    chain_index: Optional[int] = None
    start_point: Optional[Point] = None
    end_point: Optional[Point] = None


class Marker(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    mile: float
    label: str = ""
    icon: str = "star"
    mode: str = "online"
    side: str = "above"
    offset_miles: float = 0.0
    note: str = ""
    color: str = ""


class GeocodeRequest(BaseModel):
    query: str
    region: Optional[str] = None


class ProjectPointRequest(BaseModel):
    lat: float
    lon: float


class ExportRequest(BaseModel):
    route_id: str
    settings: Settings = Settings()
    markers: List[Marker] = []


class PagesRequest(BaseModel):
    route_id: str
    settings: Settings = Settings()
    markers: List[Marker] = []


class ProjectSave(BaseModel):
    name: str
    type: str = "strip"
    route_id: Optional[str] = None
    area_id: Optional[str] = None
    params: dict = {}
    settings: Settings = Settings()
    markers: List[dict] = []


@api.get("/")
def root():
    return {"message": "Linear Guide Map Creator API"}


@api.post("/routes/build")
def routes_build(req: BuildRequest):
    try:
        route = build_route(req.region.strip(), req.road_name.strip(),
                            (req.start_landmark or "").strip() or None,
                            (req.end_landmark or "").strip() or None,
                            req.chain_index,
                            req.start_point.model_dump() if req.start_point else None,
                            req.end_point.model_dump() if req.end_point else None)
    except BuildError as e:
        raise HTTPException(status_code=422, detail=e.message)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    if "candidates" in route:
        return route
    route_id = str(uuid.uuid4())
    db.routes.replace_one({"_id": route_id}, {"_id": route_id, **route,
                          "created_at": datetime.now(timezone.utc).isoformat()}, upsert=True)
    route["route_id"] = route_id
    route.pop("polyline", None)
    return route


# ---- background build jobs (production proxies kill requests >120s; polling never does) ----
_jobs = {}
_jobs_lock = threading.Lock()


def _start_job(fn):
    jid = str(uuid.uuid4())
    with _jobs_lock:
        if len(_jobs) > 300:
            for k in [k for k, v in _jobs.items() if v.get("status") != "running"][:150]:
                _jobs.pop(k, None)
        _jobs[jid] = {"status": "running"}

    def run():
        try:
            result = fn()
            with _jobs_lock:
                _jobs[jid] = {"status": "done", "result": result}
        except HTTPException as e:
            with _jobs_lock:
                _jobs[jid] = {"status": "error", "error": e.detail, "code": e.status_code}
        except Exception as e:
            with _jobs_lock:
                _jobs[jid] = {"status": "error", "error": str(e), "code": 500}
    threading.Thread(target=run, daemon=True).start()
    return {"job_id": jid}


@api.post("/routes/build/start")
def routes_build_start(req: BuildRequest):
    return _start_job(lambda: routes_build(req))


@api.get("/jobs/{jid}")
def job_status(jid: str):
    with _jobs_lock:
        j = _jobs.get(jid)
    if not j:
        raise HTTPException(status_code=404, detail="Job not found")
    return j


def _get_route(route_id):
    doc = db.routes.find_one({"_id": route_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Route not found. Rebuild the route first.")
    return doc


@api.post("/routes/{route_id}/project")
def routes_project(route_id: str, req: ProjectPointRequest):
    doc = _get_route(route_id)
    pts = [(p["lat"], p["lon"]) for p in doc["polyline"]]
    cum = [0.0]
    base = doc["polyline"][0]["mile"]
    pts_cum = [p["mile"] - base for p in doc["polyline"]]
    mile_abs, off, snapped = project_point(pts, pts_cum, (req.lat, req.lon))
    mile = round(mile_abs + base, 3)
    warning = None
    if off > 2:
        warning = f"Point is {off:.1f} mi from the route; snapped to nearest point (mile {mile})."
    return {"mile": mile, "offset_miles": round(off, 2), "warning": warning,
            "snapped": {"lat": snapped[0], "lon": snapped[1]}}


class PlacesRequest(BaseModel):
    group: str = "essentials"
    radius_ft: int = 500


@api.post("/routes/{route_id}/places")
def routes_places(route_id: str, req: PlacesRequest):
    doc = _get_route(route_id)
    try:
        places = find_places(doc, req.group, req.radius_ft)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"group": req.group, "radius_ft": req.radius_ft, "places": places}


@api.post("/geocode")
def geocode_endpoint(req: GeocodeRequest):
    q = req.query.strip()
    result = None
    try:
        if req.region:
            result = geocode(f"{q}, {req.region}")
        if not result:
            result = geocode(q)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    if not result:
        raise HTTPException(status_code=404, detail=f"Could not find '{req.query}'.")
    return result


@api.post("/revgeocode")
def revgeocode_endpoint(req: Point):
    try:
        result = revgeocode(req.lat, req.lon)
    except Exception:
        result = None
    if not result:
        raise HTTPException(status_code=404, detail="Could not identify that location.")
    return result


def _route_insets(route_doc, settings):
    out = []
    pl = route_doc.get("polyline") or []
    if len(pl) < 2:
        return out
    pts = [(p["lat"], p["lon"]) for p in pl]
    cum = [p["mile"] for p in pl]
    for aid in settings.get("attached_area_ids") or []:
        a = db.areas.find_one({"_id": aid})
        if not a:
            continue
        t = a["transform"]
        clat = t["lat0"] + (t["width_m"] * a["aspect"] / 2) / 111320.0
        clon = t["lon0"] + (t["width_m"] / 2) / (t["k"] * 111320.0)
        mile, off, _ = project_point(pts, cum, (clat, clon))
        if off < 20:
            out.append({"mile": round(mile, 2), "label": f"See area map: {a['title']}"})
    return out


@api.post("/pages")
def pages_endpoint(req: PagesRequest):
    doc = _get_route(req.route_id)
    settings = req.settings.model_dump()
    settings["insets"] = _route_insets(doc, settings)
    pages = compute_pages(doc, settings["max_pages"])
    out = []
    crowded_any = False
    for page in pages:
        built = build_page(doc, page, settings, [m.model_dump() for m in req.markers])
        crowded_any = crowded_any or built["crowded"]
        out.append(built)
    return {"pages": out, "crowded": crowded_any,
            "road_name": doc["road_name"], "region": doc["region"], "zero_label": doc["zero_label"]}


class PreloadRequest(BaseModel):
    place: str
    radius_miles: float = 5
    include_elevation: bool = False


@api.post("/regions/preload")
def regions_preload(req: PreloadRequest):
    radius = max(0.5, min(50.0, req.radius_miles))
    try:
        g = geocode(f"{req.place}, USA") or geocode(req.place)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Place lookup service is unreachable right now ({e}). Try again in a minute.")
    if not g:
        raise HTTPException(status_code=422, detail=f"Could not find '{req.place}'. Try 'City, State'.")
    rid = str(uuid.uuid4())
    name = (g.get("display_name") or req.place).split(",")[0]
    doc = region_cache.make_region_doc(rid, f"{name} ({radius:g} mi)", g["lat"], g["lon"], radius, req.place,
                                       include_elevation=req.include_elevation)
    db.regions.replace_one({"_id": rid}, doc, upsert=True)
    region_cache.start_preload(rid)
    return {"id": rid, "name": doc["name"], "status": "loading"}


@api.get("/regions")
def regions_list():
    out = []
    for r in db.regions.find():
        out.append({"id": r["_id"], "name": r["name"], "place": r.get("place", ""),
                    "radius_miles": r["radius_miles"],
                    "status": r.get("status"), "progress": r.get("progress", 0),
                    "step": r.get("step", ""), "size_mb": round(r.get("size_bytes", 0) / 1048576, 1),
                    "counts": r.get("counts", {}), "error": r.get("error", ""),
                    "created_at": r.get("created_at")})
    out.sort(key=lambda r: r["created_at"] or "", reverse=True)
    return out


@api.delete("/regions/{rid}")
def regions_delete(rid: str):
    if not db.regions.find_one({"_id": rid}):
        raise HTTPException(status_code=404, detail="Region not found")
    region_cache.delete_region(rid)
    return {"ok": True}


def _region_or_404(rid):
    r = db.regions.find_one({"_id": rid})
    if not r:
        raise HTTPException(status_code=404, detail="Region not found")
    return r


@api.post("/regions/{rid}/pause")
def regions_pause(rid: str):
    _region_or_404(rid)
    region_cache.request_pause(rid)
    return {"ok": True}


@api.post("/regions/{rid}/resume")
def regions_resume(rid: str):
    r = _region_or_404(rid)
    if r.get("status") == "ready":
        return {"ok": True, "status": "ready"}
    region_cache.request_resume(rid)
    return {"ok": True, "status": "loading"}


@api.post("/regions/{rid}/cancel")
def regions_cancel(rid: str):
    _region_or_404(rid)
    region_cache.request_cancel(rid)
    return {"ok": True}


@api.get("/regions/{rid}/export")
def regions_export(rid: str):
    r = _region_or_404(rid)
    pack = region_cache.export_region(rid)
    if not pack:
        raise HTTPException(status_code=422, detail="Only fully downloaded (ready) regions can be exported.")
    fname = (r.get("name", "region").replace(" ", "_").replace("(", "").replace(")", "")) + ".gmcregion.json"
    return Response(content=json.dumps(pack), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{fname}"'})


class RegionPack(BaseModel):
    format: str = ""
    version: int = 1
    region: dict
    chunks: List[dict] = []


@api.post("/regions/import")
def regions_import(pack: RegionPack):
    if pack.format != "gmc-region-pack":
        raise HTTPException(status_code=422, detail="That file is not a region pack (.gmcregion.json).")
    try:
        rid, name = region_cache.import_region(pack.region, pack.chunks)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"id": rid, "name": name}


@api.post("/demo/seed")
def demo_seed():
    path = Path(getattr(sys, "_MEIPASS", ROOT_DIR)) / "demo_pack.json"
    if not path.exists():
        path = ROOT_DIR / "demo_pack.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Demo pack is not bundled with this build.")
    pack = json.loads(path.read_text())
    for rid, r in (pack.get("routes") or {}).items():
        db.routes.replace_one({"_id": rid}, {"_id": rid, **{k: v for k, v in r.items() if k != "_id"}}, upsert=True)
    for aid, a in (pack.get("areas") or {}).items():
        db.areas.replace_one({"_id": aid}, {"_id": aid, **{k: v for k, v in a.items() if k != "_id"}}, upsert=True)
    n = 0
    for p in pack.get("projects", []):
        pid = p["id"]
        doc = {"_id": pid, **{k: v for k, v in p.items() if k != "id"}}
        doc.setdefault("updated_at", datetime.now(timezone.utc).isoformat())
        db.projects.replace_one({"_id": pid}, doc, upsert=True)
        n += 1
    return {"projects": n}


class AreaBuildRequest(BaseModel):
    region: str
    mode: str = "downtown"
    query: str = ""
    radius_ft: int = 1320
    include_buildings: bool = False
    center: Optional[Point] = None


class AreaMarker(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    x: float
    y: float
    label: str = ""
    icon: str = "star"
    color: str = ""
    note: str = ""


class AreaExportRequest(BaseModel):
    area_id: str
    settings: Settings = Settings()
    markers: List[AreaMarker] = []


class LocateRequest(BaseModel):
    query: str


@api.post("/areas/build")
def areas_build(req: AreaBuildRequest):
    try:
        area = build_area(req.region.strip(), req.mode, req.query.strip(), req.radius_ft, req.include_buildings,
                          req.center.model_dump() if req.center else None)
    except AreaError as e:
        raise HTTPException(status_code=422, detail=e.message)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    area_id = str(uuid.uuid4())
    db.areas.replace_one({"_id": area_id}, {"_id": area_id, **area,
                         "created_at": datetime.now(timezone.utc).isoformat()}, upsert=True)
    return {"area_id": area_id, **area}


@api.post("/areas/build/start")
def areas_build_start(req: AreaBuildRequest):
    return _start_job(lambda: areas_build(req))


def _get_area(area_id):
    doc = db.areas.find_one({"_id": area_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Area map not found. Rebuild it first.")
    return doc


@api.get("/areas/{area_id}")
def get_area(area_id: str):
    doc = _get_area(area_id)
    return {"area_id": area_id, **{k: v for k, v in doc.items() if k != "_id"}}


@api.post("/areas/{area_id}/locate")
def area_locate(area_id: str, req: LocateRequest):
    doc = _get_area(area_id)
    try:
        return locate_in_area(doc, req.query.strip())
    except AreaError as e:
        raise HTTPException(status_code=404, detail=e.message)


@api.post("/areas/{area_id}/places")
def area_places(area_id: str, req: PlacesRequest):
    doc = _get_area(area_id)
    try:
        places = find_places_in_area(doc, req.group)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"group": req.group, "places": places}


@api.post("/export/area-pdf")
def export_area_pdf(req: AreaExportRequest):
    doc = _get_area(req.area_id)
    pdf_bytes = render_area_pdf(doc, req.settings.model_dump(), [m.model_dump() for m in req.markers])
    fname = doc["title"].replace(" ", "_").lower() + "_area_map.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{fname}"'})


def _area_attachments(settings):
    jobs = []
    for aid in settings.get("attached_area_ids") or []:
        adoc = db.areas.find_one({"_id": aid})
        if not adoc:
            continue
        ap = next((d for d in db.projects.find() if d.get("area_id") == aid), None)
        jobs.append({"area": adoc, "markers": (ap or {}).get("markers", [])})
    return jobs


@api.post("/export/pdf")
def export_pdf(req: ExportRequest):
    doc = _get_route(req.route_id)
    settings = req.settings.model_dump()
    settings["insets"] = _route_insets(doc, settings)
    pdf_bytes = render_pdf(doc, settings, [m.model_dump() for m in req.markers],
                           attachments=_area_attachments(settings))
    fname = doc["road_name"].replace(" ", "_").lower() + "_guide_map.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{fname}"'})


class BatchExportRequest(BaseModel):
    project_ids: List[str]
    title: str = "Guide Book"


@api.post("/export/batch")
def export_batch(req: BatchExportRequest):
    jobs, skipped = [], []
    for pid in req.project_ids:
        p = db.projects.find_one({"_id": pid})
        if not p:
            continue
        if p.get("type") == "area":
            adoc = db.areas.find_one({"_id": p.get("area_id")})
            if not adoc:
                skipped.append(p["name"])
                continue
            jobs.append({"name": p["name"], "area": adoc, "settings": p.get("settings", {}),
                         "markers": p.get("markers", [])})
            continue
        doc = db.routes.find_one({"_id": p["route_id"]})
        if not doc:
            skipped.append(p["name"])
            continue
        settings = p.get("settings", {})
        settings = {**settings, "insets": _route_insets(doc, settings)}
        jobs.append({"name": p["name"], "route": doc, "settings": settings,
                     "markers": p.get("markers", []),
                     "attachments": _area_attachments(settings)})
    if not jobs:
        detail = "No exportable projects found."
        if skipped:
            detail += f" Routes missing for: {', '.join(skipped)} — open and rebuild them first."
        raise HTTPException(status_code=404, detail=detail)
    pdf_bytes = render_book(req.title, jobs)
    headers = {"Content-Disposition": 'attachment; filename="guide_book.pdf"'}
    if skipped:
        headers["X-Skipped-Projects"] = ", ".join(skipped)
    return Response(content=pdf_bytes, media_type="application/pdf", headers=headers)


@api.get("/projects/export")
def export_projects():
    projects = []
    routes = {}
    for d in db.projects.find():
        pid = d["_id"]
        projects.append({"id": pid, "name": d["name"], "route_id": d["route_id"],
                         "params": d.get("params", {}), "settings": d.get("settings", {}),
                         "markers": d.get("markers", []), "updated_at": d.get("updated_at"),
                         "share_token": d.get("share_token")})
        r = db.routes.find_one({"_id": d["route_id"]})
        if r:
            routes[d["route_id"]] = {k: v for k, v in r.items() if k != "_id"}
    payload = {"version": 1, "app": "guide-map-creator", "projects": projects, "routes": routes}
    return Response(content=json.dumps(payload), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="guide_map_projects.json"'})


class ImportPayload(BaseModel):
    version: int = 1
    projects: List[dict] = []
    routes: dict = {}


@api.post("/projects/import")
def import_projects(payload: ImportPayload):
    for rid, r in payload.routes.items():
        db.routes.replace_one({"_id": rid}, {"_id": rid, **{k: v for k, v in r.items() if k != "_id"}}, upsert=True)
    count = 0
    for p in payload.projects:
        if not p.get("name") or not p.get("route_id"):
            continue
        pid = p.get("id") or str(uuid.uuid4())
        doc = {"_id": pid, "name": p["name"], "route_id": p["route_id"],
               "params": p.get("params", {}), "settings": p.get("settings", {}),
               "markers": p.get("markers", []),
               "updated_at": p.get("updated_at") or datetime.now(timezone.utc).isoformat()}
        if p.get("share_token"):
            doc["share_token"] = p["share_token"]
        db.projects.replace_one({"_id": pid}, doc, upsert=True)
        count += 1
    if count == 0:
        raise HTTPException(status_code=422, detail="No valid projects found in that file.")
    return {"imported": count, "routes": len(payload.routes)}


@api.post("/projects/{pid}/duplicate")
def duplicate_project(pid: str):
    p = db.projects.find_one({"_id": pid})
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    new_id = str(uuid.uuid4())
    doc = {"_id": new_id, "name": f"{p['name']} (copy)", "type": p.get("type", "strip"),
           "route_id": p.get("route_id"), "area_id": p.get("area_id"),
           "params": p.get("params", {}), "settings": p.get("settings", {}),
           "markers": p.get("markers", []),
           "updated_at": datetime.now(timezone.utc).isoformat()}
    db.projects.insert_one(doc)
    return {"id": new_id, "name": doc["name"]}


@api.post("/projects/{pid}/share")
def share_project(pid: str):
    p = db.projects.find_one({"_id": pid})
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    token = p.get("share_token") or uuid.uuid4().hex[:12]
    db.projects.update_one({"_id": pid}, {"$set": {"share_token": token}})
    return {"token": token}


@api.delete("/projects/{pid}/share")
def revoke_share(pid: str):
    p = db.projects.find_one({"_id": pid})
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    db.projects.update_one({"_id": pid}, {"$set": {"share_token": None}})
    return {"ok": True}


@api.get("/share/{token}/pdf")
def shared_pdf(token: str):
    p = next((d for d in db.projects.find() if d.get("share_token") == token), None)
    if not p:
        raise HTTPException(status_code=404, detail="Share link not found or revoked.")
    settings = Settings(**(p.get("settings") or {})).model_dump()
    if p.get("type") == "area":
        adoc = db.areas.find_one({"_id": p.get("area_id")})
        if not adoc:
            raise HTTPException(status_code=404, detail="The map data behind this link is no longer available.")
        pdf_bytes = render_area_pdf(adoc, settings, p.get("markers", []))
        fname = adoc["title"].replace(" ", "_").lower() + "_area_map.pdf"
        return Response(content=pdf_bytes, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    doc = db.routes.find_one({"_id": p["route_id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="The map data behind this link is no longer available.")
    pdf_bytes = render_pdf(doc, settings, p.get("markers", []))
    fname = doc["road_name"].replace(" ", "_").lower() + "_guide_map.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{fname}"'})


@api.get("/share/{token}")
def get_shared(token: str):
    p = next((d for d in db.projects.find() if d.get("share_token") == token), None)
    if not p:
        raise HTTPException(status_code=404, detail="Share link not found or revoked.")
    settings = Settings(**(p.get("settings") or {})).model_dump()
    if p.get("type") == "area":
        adoc = db.areas.find_one({"_id": p.get("area_id")})
        if not adoc:
            raise HTTPException(status_code=404, detail="The map data behind this link is no longer available.")
        return {"type": "area", "name": p["name"], "settings": settings,
                "area": {k: v for k, v in adoc.items() if k != "_id"},
                "markers": p.get("markers", []),
                "road_name": adoc["title"], "region": adoc.get("region", ""), "total_miles": 0}
    doc = db.routes.find_one({"_id": p["route_id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="The map data behind this link is no longer available.")
    pages = compute_pages(doc, settings["max_pages"])
    out = [build_page(doc, page, settings, p.get("markers", [])) for page in pages]
    return {"type": "strip", "name": p["name"], "settings": settings, "road_name": doc["road_name"],
            "region": doc["region"], "zero_label": doc["zero_label"],
            "total_miles": doc["total_miles"], "pages": out}


class BookPageModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    type: str = "text"
    blocks: List[dict] = []
    project_id: Optional[str] = None


class BookSave(BaseModel):
    name: str
    page_size: str = "book"
    font: str = "sans"
    front_cover: dict = {"blocks": []}
    back_cover: dict = {"blocks": []}
    pages: List[BookPageModel] = []
    qr: dict = {}


class BookExportRequest(BaseModel):
    mode: str = "digital"


def _get_book(bid):
    doc = db.books.find_one({"_id": bid})
    if not doc:
        raise HTTPException(status_code=404, detail="Book not found")
    return doc


@api.get("/books")
def list_books():
    out = []
    for d in db.books.find().sort("updated_at", -1).limit(100):
        out.append({"id": d["_id"], "name": d["name"], "page_size": d.get("page_size", "book"),
                    "font": d.get("font", "sans"), "n_pages": len(d.get("pages", [])),
                    "updated_at": d.get("updated_at")})
    return out


@api.post("/books")
def create_book(req: BookSave):
    bid = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    doc = {"_id": bid, **req.model_dump(), "created_at": now, "updated_at": now}
    db.books.insert_one(doc)
    return {"id": bid, **{k: v for k, v in doc.items() if k != "_id"}}


@api.get("/books/{bid}")
def get_book(bid: str):
    doc = _get_book(bid)
    return {"id": bid, **{k: v for k, v in doc.items() if k != "_id"}}


@api.put("/books/{bid}")
def update_book(bid: str, req: BookSave):
    fields = {**req.model_dump(), "updated_at": datetime.now(timezone.utc).isoformat()}
    res = db.books.update_one({"_id": bid}, {"$set": fields})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Book not found")
    return {"id": bid, "ok": True}


@api.delete("/books/{bid}")
def delete_book(bid: str):
    db.books.delete_one({"_id": bid})
    return {"ok": True}


@api.post("/books/{bid}/export")
def export_book(bid: str, req: BookExportRequest):
    book = _get_book(bid)
    pdf_bytes = render_book_pdf(book, _book_items(book), req.mode)
    suffix = "_print_ready" if req.mode == "print" else ""
    fname = book["name"].replace(" ", "_").lower() + suffix + ".pdf"
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{fname}"'})


def _book_items(book):
    items = []
    for page in book.get("pages", []):
        if page.get("type") == "map" and page.get("project_id"):
            p = db.projects.find_one({"_id": page["project_id"]})
            if not p:
                items.append({"kind": "missing"})
                continue
            if p.get("type") == "area":
                adoc = db.areas.find_one({"_id": p.get("area_id")})
                if adoc:
                    items.append({"kind": "area", "area": adoc, "settings": p.get("settings", {}),
                                  "markers": p.get("markers", [])})
                else:
                    items.append({"kind": "missing"})
            else:
                rdoc = db.routes.find_one({"_id": p.get("route_id")})
                if rdoc:
                    settings = {**p.get("settings", {})}
                    settings["insets"] = _route_insets(rdoc, settings)
                    items.append({"kind": "strip", "route": rdoc, "settings": settings,
                                  "markers": p.get("markers", [])})
                else:
                    items.append({"kind": "missing"})
        elif page.get("type") == "sponsors":
            items.append({"kind": "sponsors"})
        else:
            items.append({"kind": "blocks", "blocks": page.get("blocks", [])})
    return items


class PublishRequest(BaseModel):
    description: str = ""


@api.post("/books/{bid}/publish")
def publish_book(bid: str, req: PublishRequest, user: dict = Depends(get_current_user)):
    book = _get_book(bid)
    existing = db.published_guides.find_one({"book_id": bid})
    if existing and existing.get("user_id") != user["id"]:
        raise HTTPException(status_code=403, detail="This book was published by another account")
    token = existing["_id"] if existing else secrets.token_hex(5)
    try:
        from book_render import render_cover_png
        cover = render_cover_png(book)
    except Exception:
        cover = None
    now = datetime.now(timezone.utc).isoformat()
    doc = {"_id": token, "book_id": bid, "user_id": user["id"],
           "creator_name": user.get("name") or user["email"],
           "title": book["name"], "description": req.description.strip(), "cover": cover,
           "views": existing.get("views", 0) if existing else 0,
           "downloads": existing.get("downloads", 0) if existing else 0,
           "published_at": existing.get("published_at", now) if existing else now, "updated_at": now}
    db.published_guides.replace_one({"_id": token}, doc, upsert=True)
    return {"token": token, "url_path": f"/guide/{token}"}


@api.get("/books/{bid}/publish-status")
def publish_status(bid: str, user: dict = Depends(get_current_user)):
    doc = db.published_guides.find_one({"book_id": bid})
    if not doc or doc.get("user_id") != user["id"]:
        return {"published": False}
    return {"published": True, "token": doc["_id"], "description": doc.get("description", ""),
            "views": doc.get("views", 0), "downloads": doc.get("downloads", 0),
            "published_at": doc.get("published_at")}


@api.delete("/books/{bid}/publish")
def unpublish_book(bid: str, user: dict = Depends(get_current_user)):
    doc = db.published_guides.find_one({"book_id": bid})
    if doc and doc.get("user_id") != user["id"]:
        raise HTTPException(status_code=403, detail="Not your published guide")
    if doc:
        db.published_guides.delete_one({"_id": doc["_id"]})
    return {"ok": True}


@api.get("/my/guides")
def my_guides(user: dict = Depends(get_current_user)):
    out = []
    for d in db.published_guides.find({"user_id": user["id"]}).sort("updated_at", -1).limit(100):
        out.append({"token": d["_id"], "title": d.get("title"), "description": d.get("description", ""),
                    "cover": d.get("cover"), "views": d.get("views", 0), "downloads": d.get("downloads", 0),
                    "published_at": d.get("published_at"), "book_id": d.get("book_id")})
    return out


@api.get("/guides/{token}")
def get_guide(token: str):
    doc = db.published_guides.find_one({"_id": token})
    if not doc:
        raise HTTPException(status_code=404, detail="This guide is no longer published")
    db.published_guides.update_one({"_id": token}, {"$set": {"views": doc.get("views", 0) + 1}})
    return {"token": token, "title": doc.get("title"), "description": doc.get("description", ""),
            "cover": doc.get("cover"), "creator_name": doc.get("creator_name", ""),
            "views": doc.get("views", 0) + 1, "downloads": doc.get("downloads", 0),
            "published_at": doc.get("published_at")}


@api.get("/guides/{token}/pdf")
def guide_pdf(token: str):
    doc = db.published_guides.find_one({"_id": token})
    if not doc:
        raise HTTPException(status_code=404, detail="This guide is no longer published")
    book = db.books.find_one({"_id": doc["book_id"]})
    if not book:
        raise HTTPException(status_code=404, detail="The creator removed this guide book")
    pdf_bytes = render_book_pdf(book, _book_items(book), "digital")
    db.published_guides.update_one({"_id": token}, {"$set": {"downloads": doc.get("downloads", 0) + 1}})
    fname = (doc.get("title") or "guide").replace(" ", "_").lower() + ".pdf"
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{fname}"'})


@api.post("/projects")
def save_project(req: ProjectSave):
    pid = str(uuid.uuid4())
    doc = {"_id": pid, "name": req.name, "type": req.type, "route_id": req.route_id,
           "area_id": req.area_id, "params": req.params,
           "settings": req.settings.model_dump(), "markers": req.markers,
           "updated_at": datetime.now(timezone.utc).isoformat()}
    db.projects.insert_one(doc)
    return {"id": pid, **{k: v for k, v in doc.items() if k != "_id"}}


@api.put("/projects/{pid}")
def update_project(pid: str, req: ProjectSave):
    doc = {"name": req.name, "type": req.type, "route_id": req.route_id,
           "area_id": req.area_id, "params": req.params,
           "settings": req.settings.model_dump(), "markers": req.markers,
           "updated_at": datetime.now(timezone.utc).isoformat()}
    res = db.projects.update_one({"_id": pid}, {"$set": doc})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"id": pid, **doc}


@api.get("/projects")
def list_projects():
    out = []
    for d in db.projects.find().sort("updated_at", -1).limit(50):
        out.append({"id": d["_id"], "name": d["name"], "type": d.get("type", "strip"),
                    "route_id": d.get("route_id"), "area_id": d.get("area_id"),
                    "params": d.get("params", {}), "settings": d.get("settings", {}),
                    "markers": d.get("markers", []), "updated_at": d.get("updated_at"),
                    "shared": bool(d.get("share_token"))})
    return out


@api.delete("/projects/{pid}")
def delete_project(pid: str):
    db.projects.delete_one({"_id": pid})
    return {"ok": True}


class CaptureRequest(BaseModel):
    center: Point
    zoom: float
    width: int = 1200
    height: int = 800
    pins: dict = {}
    decorations: bool = True


@api.post("/roadat")
def roadat_endpoint(req: Point):
    try:
        r = revgeocode_road(req.lat, req.lon)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Road lookup failed: {e}")
    return r or {"road": "", "region": ""}


@api.get("/version")
def get_version():
    return {"version": APP_VERSION, "mode": "desktop" if os.environ.get("USE_LOCAL_DB") == "1" else "cloud"}


@api.get("/qr.png")
def qr_preview(url: str, color: str = "#000000"):
    from qr_stamp import qr_png_bytes
    return Response(content=qr_png_bytes(url, fill=color), media_type="image/png")


@api.post("/captures")
def create_capture(req: CaptureRequest):
    from mapshot import render_mapshot
    try:
        data_url, w, h = render_mapshot(req.center.lat, req.center.lon, req.zoom, req.width, req.height, req.pins, req.decorations)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Could not capture the map view: {e}")
    name = "Map view"
    try:
        r = revgeocode(req.center.lat, req.center.lon)
        if r and r.get("region"):
            name = r["region"]
    except Exception:
        pass
    cid = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    doc = {"_id": cid, "name": name, "data": data_url, "ar": round(h / w, 4),
           "width": w, "height": h, "created_at": now}
    db.captures.insert_one(doc)
    return {"id": cid, **{k: v for k, v in doc.items() if k != "_id"}}


@api.get("/captures")
def list_captures():
    out = []
    for d in db.captures.find().sort("created_at", -1).limit(50):
        out.append({"id": d["_id"], "name": d.get("name", "Map view"), "data": d.get("data"),
                    "caption": d.get("caption", ""),
                    "ar": d.get("ar", 0.67), "created_at": d.get("created_at")})
    return out


class CaptureUpdate(BaseModel):
    name: str = ""
    caption: str = ""


@api.patch("/captures/{cid}")
def update_capture(cid: str, req: CaptureUpdate):
    res = db.captures.update_one({"_id": cid}, {"$set": {"name": req.name.strip() or "Map view",
                                                         "caption": req.caption.strip()}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Capture not found")
    return {"ok": True}


@api.delete("/captures/{cid}")
def delete_capture(cid: str):
    db.captures.delete_one({"_id": cid})
    return {"ok": True}


class TrackLinkSave(BaseModel):
    url: str
    label: str = ""


@api.post("/track-links")
def create_track_link(req: TrackLinkSave):
    tid = str(uuid.uuid4())[:8]
    doc = {"_id": tid, "url": req.url.strip(), "label": req.label.strip(),
           "scans": 0, "last_scan": None, "created_at": datetime.now(timezone.utc).isoformat()}
    db.track_links.insert_one(doc)
    return {"id": tid, **{k: v for k, v in doc.items() if k != "_id"}}


@api.put("/track-links/{tid}")
def update_track_link(tid: str, req: TrackLinkSave):
    res = db.track_links.update_one({"_id": tid}, {"$set": {"url": req.url.strip(), "label": req.label.strip()}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Tracking link not found")
    return {"id": tid, "ok": True}


@api.get("/track-links")
def list_track_links():
    out = []
    for d in db.track_links.find().sort("created_at", -1).limit(200):
        out.append({"id": d["_id"], "url": d.get("url"), "label": d.get("label", ""),
                    "scans": d.get("scans", 0), "last_scan": d.get("last_scan"),
                    "created_at": d.get("created_at")})
    return out


@api.delete("/track-links/{tid}")
def delete_track_link(tid: str):
    db.track_links.delete_one({"_id": tid})
    return {"ok": True}


@api.get("/s/{tid}")
def scan_redirect(tid: str):
    doc = db.track_links.find_one({"_id": tid})
    if not doc:
        raise HTTPException(status_code=404, detail="This link is no longer active")
    now = datetime.now(timezone.utc).isoformat()
    log = (doc.get("log") or [])[-1999:] + [now]
    db.track_links.update_one({"_id": tid}, {"$set": {"scans": doc.get("scans", 0) + 1,
                                                      "last_scan": now, "log": log}})
    return RedirectResponse(url=doc["url"], status_code=302)


@api.get("/track-links/{tid}/report")
def track_link_report(tid: str, scan_url: str = ""):
    doc = db.track_links.find_one({"_id": tid})
    if not doc:
        raise HTTPException(status_code=404, detail="Tracking link not found")
    from sponsor_report import render_report
    pdf = render_report(doc, scan_url or f"/api/s/{tid}")
    fname = (doc.get("label") or "sponsor").replace(" ", "_").lower() + "_scan_report.pdf"
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{fname}"'})


app.include_router(api)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)
