import math
import re

from overpass_client import geocode, overpass_query

M_PER_DEG = 111320.0

MAJOR = {"motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link", "secondary_link"}
MINOR = {"tertiary", "residential", "unclassified", "living_street", "road", "tertiary_link"}
SERVICE = {"service"}
TRAIL = {"footway", "path", "track", "cycleway", "steps", "bridleway", "pedestrian"}

POI_DEFS = [
    ("restroom", "R", lambda t: t.get("amenity") == "toilets"),
    ("parking", "P", lambda t: t.get("amenity") == "parking"),
    ("water", "W", lambda t: t.get("amenity") == "drinking_water"),
    ("picnic", "T", lambda t: t.get("leisure") == "picnic_table" or t.get("tourism") == "picnic_site"),
    ("viewpoint", "V", lambda t: t.get("tourism") == "viewpoint"),
    ("info", "i", lambda t: t.get("tourism") == "information"),
    ("camp", "C", lambda t: t.get("tourism") == "camp_site"),
    ("shelter", "S", lambda t: t.get("amenity") == "shelter"),
]

POI_LABELS = {"restroom": "Restroom", "parking": "Parking", "water": "Drinking Water", "picnic": "Picnic",
              "viewpoint": "Viewpoint", "info": "Info", "camp": "Campground", "shelter": "Shelter"}

GENERIC_TOKENS = {"park", "state", "national", "county", "city", "the", "of", "recreation", "area"}


class AreaError(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


def _classify(hw):
    if hw in MAJOR:
        return "major"
    if hw in MINOR:
        return "minor"
    if hw in SERVICE:
        return "service"
    if hw in TRAIL:
        return "trail"
    return None


def _content_query(bb):
    return f"""[out:json][timeout:90];
(
  way["highway"]{bb};
  way["waterway"~"river|stream|canal"]{bb};
  way["natural"="water"]{bb};
  node["amenity"~"^(toilets|parking|drinking_water|shelter)$"]{bb};
  way["amenity"="parking"]{bb};
  node["leisure"="picnic_table"]{bb};
  node["tourism"~"^(picnic_site|viewpoint|information|camp_site)$"]{bb};
);
out geom;"""


def _find_park_boundary(query, region):
    """Returns (title, rings_or_None, (s, n, w, e) bbox). Uses the geocoder's park bbox;
    Overpass is only asked for small leisure boundaries inside it (avoids giant protected-area relations)."""
    g = geocode(f"{query}, {region}") or geocode(query)
    if not g:
        raise AreaError(f"Could not find '{query}' near {region}. Check the park name.")
    title = (g.get("display_name") or query).split(",")[0] or query
    bbg = g.get("boundingbox") or []
    if len(bbg) == 4 and 0.0008 < (bbg[1] - bbg[0]) < 0.6:
        s, n, w, e = bbg[0], bbg[1], bbg[2], bbg[3]
    else:
        lat, lon = g["lat"], g["lon"]
        dlat = 0.008
        dlon = dlat / max(0.2, math.cos(math.radians(lat)))
        s, n, w, e = lat - dlat, lat + dlat, lon - dlon, lon + dlon
    pad_lat = max(0.0015, (n - s) * 0.12)
    pad_lon = max(0.0022, (e - w) * 0.12)
    s, n, w, e = s - pad_lat, n + pad_lat, w - pad_lon, e + pad_lon

    rings = []
    tokens = [t for t in re.split(r"[^a-z0-9]+", query.lower()) if t and t not in GENERIC_TOKENS]
    rx = ".*".join(re.escape(t) for t in tokens) if tokens else re.escape(query.lower().strip())
    bb = f"({s:.4f},{w:.4f},{n:.4f},{e:.4f})"
    q = f"""[out:json][timeout:45];
(
  way["leisure"~"park|nature_reserve|recreation_ground|garden"]["name"~"{rx}",i]{bb};
  relation["leisure"~"park|nature_reserve|recreation_ground"]["name"~"{rx}",i]{bb};
);
out geom;"""
    try:
        data = overpass_query(q)
        for el in data.get("elements", []):
            if el.get("type") == "way" and el.get("geometry"):
                rings.append([(p["lat"], p["lon"]) for p in el["geometry"]])
            elif el.get("type") == "relation":
                for m in el.get("members", []):
                    if m.get("type") == "way" and m.get("geometry") and m.get("role") in ("outer", ""):
                        rings.append([(p["lat"], p["lon"]) for p in m["geometry"]])
    except RuntimeError:
        pass
    return title, rings or None, (s, n, w, e)


def build_area(region, mode, query, radius_ft=1320, include_buildings=False, center=None):
    boundary = None
    title = query
    if mode == "park":
        if not query:
            raise AreaError("Park maps need the park's name.")
        title, boundary, (s, n, w, e) = _find_park_boundary(query, region)
    else:
        if center and center.get("lat") is not None:
            g = {"lat": float(center["lat"]), "lon": float(center["lon"])}
            title = query or "Selected Area"
        else:
            if not query:
                raise AreaError("Give a center point (address/landmark) or drop a pin on the map.")
            g = geocode(f"{query}, {region}") or geocode(query)
            if not g:
                raise AreaError(f"Could not find '{query}'. Try an address or landmark plus the city.")
        radius_m = max(100, min(3000, radius_ft * 0.3048))
        dlat = radius_m / M_PER_DEG
        dlon = dlat / max(0.2, math.cos(math.radians(g["lat"])))
        s, n = g["lat"] - dlat, g["lat"] + dlat
        w, e = g["lon"] - dlon, g["lon"] + dlon

    lat0, lon0 = s, w
    k = math.cos(math.radians((s + n) / 2))

    def xy(lat, lon):
        return (lon - lon0) * k * M_PER_DEG, (lat - lat0) * M_PER_DEG

    width_m = xy(s, e)[0] or 1.0
    height_m = xy(n, w)[1] or 1.0
    aspect = height_m / width_m

    def norm(lat, lon):
        x, y = xy(lat, lon)
        return round(x / width_m, 4), round(y / width_m, 4)

    bb = f"({s:.4f},{w:.4f},{n:.4f},{e:.4f})"
    from region_cache import content_response, buildings_response
    data = content_response(s, w, n, e) or overpass_query(_content_query(bb))

    roads, water_lines, water_polys, pois = [], [], [], []
    name_best = {}
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        if el.get("type") == "way" and el.get("geometry"):
            raw = [(p["lat"], p["lon"]) for p in el["geometry"]]
            if not any(s <= p[0] <= n and w <= p[1] <= e for p in raw):
                continue
            step = max(1, len(raw) // 80)
            sampled = raw[::step]
            if sampled[-1] != raw[-1]:
                sampled.append(raw[-1])
            npts = [norm(*p) for p in sampled]
            if "highway" in tags:
                kind = _classify(tags.get("highway"))
                if not kind:
                    continue
                name = (tags.get("name") or "").strip()
                roads.append({"name": name, "kind": kind, "pts": npts})
                if name:
                    ln = len(npts)
                    prev = name_best.get(name)
                    if not prev or ln > prev[0]:
                        mid = npts[len(npts) // 2]
                        name_best[name] = (ln, mid, kind)
            elif tags.get("natural") == "water":
                water_polys.append({"name": tags.get("name", ""), "pts": npts})
            elif "waterway" in tags:
                water_lines.append({"name": tags.get("name", ""), "pts": npts})
            if tags.get("amenity") == "parking":
                c = el.get("geometry")
                lat_c = sum(p["lat"] for p in c) / len(c)
                lon_c = sum(p["lon"] for p in c) / len(c)
                x, y = norm(lat_c, lon_c)
                pois.append({"x": x, "y": y, "kind": "parking", "label": tags.get("name", "")})
        elif el.get("type") == "node":
            hit = next(((kd, gl) for kd, gl, pred in POI_DEFS if pred(tags)), None)
            if not hit:
                continue
            x, y = norm(el["lat"], el["lon"])
            if not (0 <= x <= 1 and 0 <= y <= aspect):
                continue
            pois.append({"x": x, "y": y, "kind": hit[0], "label": (tags.get("name") or "").strip()[:36]})

    if not roads and not boundary:
        raise AreaError("No mapped streets found in that area — try a wider radius or a different center.")

    buildings = []
    warnings = []
    if include_buildings:
        try:
            bdata = buildings_response(s, w, n, e) or overpass_query(f'[out:json][timeout:60];way["building"]{bb};out geom;')
            for el in bdata.get("elements", [])[:1200]:
                if el.get("type") != "way" or not el.get("geometry"):
                    continue
                raw = [(p["lat"], p["lon"]) for p in el["geometry"]]
                step = max(1, len(raw) // 24)
                buildings.append({"pts": [norm(*p) for p in raw[::step]]})
        except RuntimeError:
            warnings.append("Building footprints unavailable right now (map data server busy) — rebuild later to add them.")

    rank = {"major": 0, "minor": 1, "trail": 2, "service": 3}
    labels = sorted(
        [{"x": mid[0], "y": mid[1], "text": nm, "kind": kd}
         for nm, (ln, mid, kd) in name_best.items()],
        key=lambda L: (rank.get(L["kind"], 9),),
    )[:36]

    # dedupe pois within ~1.5% of width
    dedup = []
    for p in pois:
        if any(q["kind"] == p["kind"] and abs(q["x"] - p["x"]) < 0.015 and abs(q["y"] - p["y"]) < 0.015 for q in dedup):
            continue
        dedup.append(p)

    area = {
        "mode": mode,
        "title": title,
        "region": region,
        "aspect": round(aspect, 4),
        "width_ft": round(width_m * 3.28084),
        "transform": {"lat0": lat0, "lon0": lon0, "k": k, "width_m": width_m},
        "boundary": [[norm(*p) for p in r[::max(1, len(r) // 150)]] for r in boundary] if boundary else None,
        "buildings": buildings,
        "roads": roads[:900],
        "water_lines": water_lines[:120],
        "water_polys": water_polys[:120],
        "pois": dedup[:120],
        "labels": labels,
        "warnings": warnings,
    }
    return area


def locate_in_area(area, query):
    g = geocode(f"{query}, {area.get('region', '')}") or geocode(query)
    if not g:
        raise AreaError(f"Could not find '{query}'.")
    t = area["transform"]
    x = (g["lon"] - t["lon0"]) * t["k"] * M_PER_DEG / t["width_m"]
    y = (g["lat"] - t["lat0"]) * M_PER_DEG / t["width_m"]
    inside = -0.02 <= x <= 1.02 and -0.02 <= y <= area["aspect"] + 0.02
    return {"x": round(max(0.0, min(1.0, x)), 4),
            "y": round(max(0.0, min(area["aspect"], y)), 4),
            "inside": inside, "display_name": g.get("display_name", "")}
