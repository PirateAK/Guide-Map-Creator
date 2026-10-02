import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from fastapi import FastAPI, APIRouter, HTTPException, Response
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

from geometry import cumulative_miles, project_point
from map_layout import build_page, compute_pages
from overpass_client import geocode
from pdf_render import render_book, render_pdf
from places import find_places
from route_builder import BuildError, build_route
from db_conn import get_client_db

client, db = get_client_db()

app = FastAPI(title="Linear Guide Map Creator")
api = APIRouter(prefix="/api")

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
    toggles: Toggles = Toggles()


class BuildRequest(BaseModel):
    region: str
    road_name: str
    start_landmark: Optional[str] = None
    end_landmark: Optional[str] = None
    chain_index: Optional[int] = None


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
    route_id: str
    params: dict = {}
    settings: Settings = Settings()
    markers: List[Marker] = []


@api.get("/")
def root():
    return {"message": "Linear Guide Map Creator API"}


@api.post("/routes/build")
def routes_build(req: BuildRequest):
    try:
        route = build_route(req.region.strip(), req.road_name.strip(),
                            (req.start_landmark or "").strip() or None,
                            (req.end_landmark or "").strip() or None,
                            req.chain_index)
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
    if req.region:
        result = geocode(f"{q}, {req.region}")
    if not result:
        result = geocode(q)
    if not result:
        raise HTTPException(status_code=404, detail=f"Could not find '{req.query}'.")
    return result


@api.post("/pages")
def pages_endpoint(req: PagesRequest):
    doc = _get_route(req.route_id)
    settings = req.settings.model_dump()
    pages = compute_pages(doc, settings["max_pages"])
    out = []
    crowded_any = False
    for page in pages:
        built = build_page(doc, page, settings, [m.model_dump() for m in req.markers])
        crowded_any = crowded_any or built["crowded"]
        out.append(built)
    return {"pages": out, "crowded": crowded_any,
            "road_name": doc["road_name"], "region": doc["region"], "zero_label": doc["zero_label"]}


@api.post("/export/pdf")
def export_pdf(req: ExportRequest):
    doc = _get_route(req.route_id)
    pdf_bytes = render_pdf(doc, req.settings.model_dump(), [m.model_dump() for m in req.markers])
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
        doc = db.routes.find_one({"_id": p["route_id"]})
        if not doc:
            skipped.append(p["name"])
            continue
        jobs.append({"name": p["name"], "route": doc, "settings": p.get("settings", {}),
                     "markers": p.get("markers", [])})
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
    doc = {"_id": new_id, "name": f"{p['name']} (copy)", "route_id": p["route_id"],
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
    doc = db.routes.find_one({"_id": p["route_id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="The map data behind this link is no longer available.")
    settings = Settings(**(p.get("settings") or {})).model_dump()
    pdf_bytes = render_pdf(doc, settings, p.get("markers", []))
    fname = doc["road_name"].replace(" ", "_").lower() + "_guide_map.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{fname}"'})


@api.get("/share/{token}")
def get_shared(token: str):
    p = next((d for d in db.projects.find() if d.get("share_token") == token), None)
    if not p:
        raise HTTPException(status_code=404, detail="Share link not found or revoked.")
    doc = db.routes.find_one({"_id": p["route_id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="The map data behind this link is no longer available.")
    settings = Settings(**(p.get("settings") or {})).model_dump()
    pages = compute_pages(doc, settings["max_pages"])
    out = [build_page(doc, page, settings, p.get("markers", [])) for page in pages]
    return {"name": p["name"], "settings": settings, "road_name": doc["road_name"],
            "region": doc["region"], "zero_label": doc["zero_label"],
            "total_miles": doc["total_miles"], "pages": out}


@api.post("/projects")
def save_project(req: ProjectSave):
    pid = str(uuid.uuid4())
    doc = {"_id": pid, "name": req.name, "route_id": req.route_id, "params": req.params,
           "settings": req.settings.model_dump(), "markers": [m.model_dump() for m in req.markers],
           "updated_at": datetime.now(timezone.utc).isoformat()}
    db.projects.insert_one(doc)
    return {"id": pid, **{k: v for k, v in doc.items() if k != "_id"}}


@api.put("/projects/{pid}")
def update_project(pid: str, req: ProjectSave):
    doc = {"name": req.name, "route_id": req.route_id, "params": req.params,
           "settings": req.settings.model_dump(), "markers": [m.model_dump() for m in req.markers],
           "updated_at": datetime.now(timezone.utc).isoformat()}
    res = db.projects.update_one({"_id": pid}, {"$set": doc})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"id": pid, **doc}


@api.get("/projects")
def list_projects():
    out = []
    for d in db.projects.find().sort("updated_at", -1).limit(50):
        out.append({"id": d["_id"], "name": d["name"], "route_id": d["route_id"],
                    "params": d.get("params", {}), "settings": d.get("settings", {}),
                    "markers": d.get("markers", []), "updated_at": d.get("updated_at"),
                    "shared": bool(d.get("share_token"))})
    return out


@api.delete("/projects/{pid}")
def delete_project(pid: str):
    db.projects.delete_one({"_id": pid})
    return {"ok": True}


app.include_router(api)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)
