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
from pymongo import MongoClient
from starlette.middleware.cors import CORSMiddleware

from geometry import cumulative_miles, project_point
from map_layout import build_page, compute_pages
from overpass_client import geocode
from pdf_render import render_book, render_pdf
from route_builder import BuildError, build_route

client = MongoClient(os.environ['MONGO_URL'])
db = client[os.environ['DB_NAME']]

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
                    "markers": d.get("markers", []), "updated_at": d.get("updated_at")})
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
