import logging

from geometry import haversine
from overpass_client import overpass_query

logger = logging.getLogger(__name__)

CAT_DEFS = {
    "essentials": [
        ("fuel", 'nwr["amenity"="fuel"]', "fuel", True,
         lambda t: t.get("amenity") == "fuel"),
        ("food", 'nwr["amenity"~"^(restaurant|cafe|fast_food|bar|pub|ice_cream)$"]', "food", True,
         lambda t: t.get("amenity") in {"restaurant", "cafe", "fast_food", "bar", "pub", "ice_cream"}),
        ("lodging", 'nwr["tourism"~"^(hotel|motel|guest_house|hostel|chalet)$"]', "lodging", True,
         lambda t: t.get("tourism") in {"hotel", "motel", "guest_house", "hostel", "chalet"}),
        ("camping", 'nwr["tourism"~"^(camp_site|caravan_site)$"]', "camp", False,
         lambda t: t.get("tourism") in {"camp_site", "caravan_site"}),
        ("rest area", 'nwr["highway"="rest_area"]', "parking", False,
         lambda t: t.get("highway") == "rest_area"),
    ],
    "attractions": [
        ("viewpoint", 'nwr["tourism"="viewpoint"]', "viewpoint", False,
         lambda t: t.get("tourism") == "viewpoint"),
        ("museum", 'nwr["tourism"~"^(museum|gallery|attraction)$"]', "museum", True,
         lambda t: t.get("tourism") in {"museum", "gallery", "attraction"}),
        ("park", 'nwr["leisure"="park"]', "star", True,
         lambda t: t.get("leisure") == "park"),
        ("trailhead", 'nwr["highway"="trailhead"]', "trailhead", False,
         lambda t: t.get("highway") == "trailhead"),
    ],
    "services": [
        ("medical", 'nwr["amenity"~"^(hospital|clinic|pharmacy|doctors)$"]', "medical", True,
         lambda t: t.get("amenity") in {"hospital", "clinic", "pharmacy", "doctors"}),
        ("safety", 'nwr["amenity"~"^(police|fire_station)$"]', "info", True,
         lambda t: t.get("amenity") in {"police", "fire_station"}),
        ("bank", 'nwr["amenity"~"^(bank|atm)$"]', "shop", True,
         lambda t: t.get("amenity") in {"bank", "atm"}),
    ],
    "shopping": [
        ("shop", 'nwr["shop"]["name"]', "shop", True,
         lambda t: "shop" in t),
    ],
}

GENERIC_NAMES = {"camping": "Campground", "rest area": "Rest Area", "viewpoint": "Viewpoint", "trailhead": "Trailhead"}


def _note(tags):
    parts = []
    oh = (tags.get("opening_hours") or "").strip()
    if oh:
        parts.append(oh[:60])
    ph = (tags.get("phone") or tags.get("contact:phone") or "").strip()
    if ph:
        parts.append(ph)
    return " \u00b7 ".join(parts)[:120]


def _around_clause(polyline, radius_m):
    spacing_mi = max(radius_m, 200) / 1609.34
    sampled = [polyline[0]]
    for p in polyline[1:-1]:
        if haversine((sampled[-1]["lat"], sampled[-1]["lon"]), (p["lat"], p["lon"])) >= spacing_mi:
            sampled.append(p)
    sampled.append(polyline[-1])
    sampled = sampled[:300]
    coords = ",".join(f"{p['lat']:.5f},{p['lon']:.5f}" for p in sampled)
    return f"(around:{int(radius_m)},{coords})"


def _project(pl, lat, lon):
    import math
    coslat = math.cos(math.radians(lat)) or 1e-9
    px, py = lon * coslat, lat
    best = None
    for i in range(len(pl) - 1):
        a, b = pl[i], pl[i + 1]
        ax, ay = a["lon"] * coslat, a["lat"]
        bx, by = b["lon"] * coslat, b["lat"]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
        qx, qy = ax + t * dx, ay + t * dy
        d2 = (px - qx) ** 2 + (py - qy) ** 2
        if best is None or d2 < best[0]:
            mile = a["mile"] + t * (b["mile"] - a["mile"])
            cross = dx * (py - qy) - dy * (px - qx)
            off = haversine((lat, lon), (qy, qx / coslat))
            best = (d2, mile, off, "above" if cross > 0 else "below")
    return best[1], best[2], best[3]


def find_places(route_doc, group, radius_ft):
    defs = CAT_DEFS.get(group)
    if not defs:
        raise ValueError(f"Unknown place group '{group}'")
    pl = route_doc.get("polyline") or []
    if len(pl) < 2:
        return []
    radius_m = max(50, min(2500, int(radius_ft * 0.3048)))
    radius_deg = radius_m / 111320.0
    from region_cache import pois_response
    bs = min(p["lat"] for p in pl) - radius_deg
    bn = max(p["lat"] for p in pl) + radius_deg
    bw = min(p["lon"] for p in pl) - radius_deg * 2
    be = max(p["lon"] for p in pl) + radius_deg * 2
    data = pois_response(bs, bw, bn, be)
    if data is None:
        around = _around_clause(pl, radius_m)
        clauses = "".join(f"{sel}{around};" for _, sel, _, _, _ in defs)
        q = f"[out:json][timeout:60];({clauses});out center;"
        data = overpass_query(q)

    radius_mi = radius_m / 1609.34
    min_m, max_m = route_doc["min_mile"], route_doc["max_mile"]
    places, seen = [], []
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        hit = next(((k, ic, req) for k, _, ic, req, pred in defs if pred(tags)), None)
        if not hit:
            continue
        kind, icon, req_name = hit
        name = (tags.get("name") or "").strip()
        if not name:
            if req_name:
                continue
            name = GENERIC_NAMES.get(kind, kind.title())
        if el.get("type") == "node":
            lat, lon = el.get("lat"), el.get("lon")
        else:
            c = el.get("center") or {}
            lat, lon = c.get("lat"), c.get("lon")
        if lat is None:
            continue
        mile, off, side = _project(pl, lat, lon)
        if off > radius_mi * 1.25 + 0.02:
            continue
        if not (min_m - 0.05 <= mile <= max_m + 0.05):
            continue
        if any(s[0] == name.lower() and abs(s[1] - mile) < 0.25 for s in seen):
            continue
        seen.append((name.lower(), mile))
        places.append({
            "id": f"{el['type'][0]}{el['id']}",
            "name": name[:48],
            "kind": kind,
            "icon": icon,
            "mile": round(mile, 2),
            "side": side,
            "offset_miles": round(off, 2),
            "note": _note(tags),
            "lat": lat,
            "lon": lon,
        })
    places.sort(key=lambda p: p["mile"])
    return places[:150]


def find_places_in_area(area_doc, group):
    """Find POIs inside an area map's bbox; returns places with normalized x,y."""
    defs = CAT_DEFS.get(group)
    if not defs:
        raise ValueError(f"Unknown place group '{group}'")
    t = area_doc["transform"]
    aspect = area_doc["aspect"]
    s, w = t["lat0"], t["lon0"]
    n = s + (t["width_m"] * aspect) / 111320.0
    e = w + t["width_m"] / (t["k"] * 111320.0)
    from region_cache import pois_response
    data = pois_response(s, w, n, e)
    if data is None:
        bb = f"({s:.4f},{w:.4f},{n:.4f},{e:.4f})"
        clauses = "".join(f"{sel}{bb};" for _, sel, _, _, _ in defs)
        q = f"[out:json][timeout:60];({clauses});out center;"
        data = overpass_query(q)
    places, seen = [], []
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        hit = next(((k, ic, req) for k, _, ic, req, pred in defs if pred(tags)), None)
        if not hit:
            continue
        kind, icon, req_name = hit
        name = (tags.get("name") or "").strip()
        if not name:
            if req_name:
                continue
            name = GENERIC_NAMES.get(kind, kind.title())
        if el.get("type") == "node":
            lat, lon = el.get("lat"), el.get("lon")
        else:
            c = el.get("center") or {}
            lat, lon = c.get("lat"), c.get("lon")
        if lat is None:
            continue
        x = (lon - w) * t["k"] * 111320.0 / t["width_m"]
        y = (lat - s) * 111320.0 / t["width_m"]
        if not (0 <= x <= 1 and 0 <= y <= aspect):
            continue
        if any(sn == name.lower() and abs(sx - x) < 0.01 and abs(sy - y) < 0.01 for sn, sx, sy in seen):
            continue
        seen.append((name.lower(), x, y))
        places.append({"id": f"{el['type'][0]}{el['id']}", "name": name[:48], "kind": kind,
                       "icon": icon, "x": round(x, 4), "y": round(y, 4), "note": _note(tags)})
    places.sort(key=lambda p: p["name"].lower())
    return places[:150]
