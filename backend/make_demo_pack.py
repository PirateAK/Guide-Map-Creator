"""One-off generator: builds the bundled demo pack (Tongass Hwy strip + Downtown Ketchikan area)."""
import json
import uuid
from pathlib import Path

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / '.env')

from route_builder import build_route
from area_builder import build_area, locate_in_area
from overpass_client import geocode
from geometry import project_point
from server import Settings

route = build_route("Ketchikan, Alaska", "Tongass Highway", "Ketchikan Creek", None)
pts = [(p["lat"], p["lon"]) for p in route["polyline"]]
base = route["polyline"][0]["mile"]
pts_cum = [p["mile"] - base for p in route["polyline"]]


def mk(query, label, icon, side="above", note=""):
    g = geocode(f"{query}, Ketchikan, Alaska") or geocode(f"{query}, Ketchikan, AK, USA")
    if not g:
        print("skip (geocode miss):", query)
        return None
    mile_rel, off, _ = project_point(pts, pts_cum, (g["lat"], g["lon"]))
    mile = round(mile_rel + base, 2)
    mode = "offline" if off > 0.12 else "online"
    return {"id": str(uuid.uuid4())[:8], "mile": mile, "label": label, "icon": icon,
            "mode": mode, "side": side, "offset_miles": round(min(off, 1.5), 2),
            "note": note, "color": ""}


markers = [m for m in [
    mk("Totem Heritage Center", "Totem Heritage Center", "museum",
       note="World-class collection of 19th-century totem poles."),
    mk("Creek Street", "Creek Street", "star",
       note="Historic boardwalk district built on pilings over Ketchikan Creek."),
    mk("Rotary Beach", "Rotary Beach", "viewpoint", side="below"),
    mk("Ketchikan International Airport", "Airport Ferry", "info", side="below"),
] if m]
print("strip markers:", [(m["label"], m["mile"], m["mode"]) for m in markers])

area = build_area("Ketchikan, Alaska", "downtown", "Creek Street", 1500, True)
print("area:", area["title"], "roads:", len(area.get("roads", [])), "buildings:", len(area.get("buildings", [])))
try:
    loc = locate_in_area(area, "Creek Street")
    ax, ay = loc["x"], loc["y"]
except Exception:
    ax, ay = 0.5, round(area["aspect"] / 2, 3)
amarkers = [{"id": "demo-am1", "x": ax, "y": ay, "label": "Creek Street", "icon": "star",
             "color": "", "note": "Start your walking tour here."}]

s = Settings().model_dump()
strip_settings = {**s, "legend_note": "Sample project \u2014 Guide Map Creator demo"}

pack = {
    "format": "gmc-demo-pack",
    "version": 1,
    "routes": {"demo-route-tongass": route},
    "areas": {"demo-area-ketchikan": area},
    "projects": [
        {"id": "demo-project-strip", "name": "Demo \u2014 Tongass Highway (AK-7)", "type": "strip",
         "route_id": "demo-route-tongass", "area_id": None,
         "params": {"region": "Ketchikan, Alaska", "road_name": "Tongass Highway",
                    "start_landmark": "Ketchikan Creek", "end_landmark": ""},
         "settings": strip_settings, "markers": markers},
        {"id": "demo-project-area", "name": "Demo \u2014 Downtown Ketchikan", "type": "area",
         "route_id": None, "area_id": "demo-area-ketchikan",
         "params": {"region": "Ketchikan, Alaska", "mode": "downtown", "query": "Creek Street",
                    "radius_ft": 1500, "include_buildings": True},
         "settings": s, "markers": amarkers},
    ],
}

out = Path(__file__).parent / "demo_pack.json"
out.write_text(json.dumps(pack))
print("wrote", out, f"{out.stat().st_size / 1048576:.2f} MB")
