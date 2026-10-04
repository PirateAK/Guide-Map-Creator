import logging
import math
import re
import time
import uuid

from shapely.geometry import LineString

from geometry import bearing_deg, cardinal_label, cumulative_miles, haversine, project_point
from overpass_client import geocode, overpass_query

logger = logging.getLogger(__name__)

GENERIC_TOKENS = {"highway", "hwy", "road", "rd", "street", "st", "avenue", "ave", "drive", "dr",
                  "route", "rt", "blvd", "boulevard", "lane", "ln", "way", "north", "south", "east",
                  "west", "n", "s", "e", "w", "the"}
MAJOR_HWY = {"motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link"}


class BuildError(Exception):
    def __init__(self, message, suggestions=None):
        super().__init__(message)
        self.message = message
        self.suggestions = suggestions or []


def _distinctive_regex(road_name):
    tokens = [t for t in re.split(r"[^a-z0-9]+", road_name.lower()) if t and t not in GENERIC_TOKENS]
    if not tokens:
        tokens = [road_name.lower().strip()]
    return ".*".join(re.escape(t) for t in tokens)


def _ref_regex(road_name):
    m = re.match(r"^\s*([A-Za-z]{1,4})[\s-]*(\d+[A-Za-z]?)\s*$", road_name)
    if m:
        return f"^{m.group(1)}[ -]?{m.group(2)}$"
    return None


def _expand_bbox(bb, buf=0.35):
    # nominatim bbox: [south, north, west, east]
    s, n, w, e = bb[0], bb[1], bb[2], bb[3]
    lonbuf = buf / max(0.2, math.cos(math.radians((s + n) / 2)))
    return (s - buf, w - lonbuf, n + buf, e + lonbuf)


def fetch_road_ways(road_name, bbox):
    name_rx = _distinctive_regex(road_name)
    ref_rx = _ref_regex(road_name)
    from region_cache import highway_response
    cached = highway_response(bbox[0], bbox[1], bbox[2], bbox[3])
    if cached is not None:
        rxn = re.compile(name_rx, re.I)
        rxr = re.compile(ref_rx, re.I) if ref_rx else None
        data = {"elements": [el for el in cached["elements"]
                             if rxn.search(el.get("tags", {}).get("name") or "")
                             or (rxr and rxr.search(el.get("tags", {}).get("ref") or ""))]}
        logger.info("Road search served from offline region cache")
    else:
        bb = f"({bbox[0]:.4f},{bbox[1]:.4f},{bbox[2]:.4f},{bbox[3]:.4f})"
        clauses = f'way["highway"]["name"~"{name_rx}",i]{bb};'
        if ref_rx:
            clauses += f'way["highway"]["ref"~"{ref_rx}",i]{bb};'
        q = f"[out:json][timeout:60];({clauses});out body geom;"
        data = overpass_query(q)
    ways = []
    for el in data.get("elements", []):
        if el.get("type") == "way" and el.get("geometry"):
            ways.append({
                "id": el["id"],
                "nodes": el.get("nodes", []),
                "pts": [(g["lat"], g["lon"]) for g in el["geometry"]],
                "tags": el.get("tags", {}),
            })
    return ways


def stitch_ways(ways):
    """Greedy chain building by shared endpoint nodes (or <20m proximity). Returns list of chains (longest first)."""
    unused = {w["id"]: w for w in ways}
    chains = []

    def ends(w):
        return w["nodes"][0] if w["nodes"] else None, w["nodes"][-1] if w["nodes"] else None

    def close(p1, p2):
        return haversine(p1, p2) < 0.0125  # ~20m

    while unused:
        seed = max(unused.values(), key=lambda w: sum(haversine(w["pts"][i], w["pts"][i + 1]) for i in range(len(w["pts"]) - 1)))
        del unused[seed["id"]]
        chain = [seed]
        extended = True
        while extended:
            extended = False
            head_node, tail_node = chain[0]["nodes"][0], chain[-1]["nodes"][-1]
            head_pt, tail_pt = chain[0]["pts"][0], chain[-1]["pts"][-1]
            for w in list(unused.values()):
                a, b = ends(w)
                if a == tail_node or close(w["pts"][0], tail_pt):
                    chain.append(w)
                elif b == tail_node or close(w["pts"][-1], tail_pt):
                    w = {**w, "nodes": w["nodes"][::-1], "pts": w["pts"][::-1]}
                    chain.append(w)
                elif b == head_node or close(w["pts"][-1], head_pt):
                    chain.insert(0, w)
                elif a == head_node or close(w["pts"][0], head_pt):
                    w = {**w, "nodes": w["nodes"][::-1], "pts": w["pts"][::-1]}
                    chain.insert(0, w)
                else:
                    continue
                del unused[w["id"]]
                extended = True
                break
    # length
        chains.append(chain)

    def chain_len(ch):
        total = 0
        for w in ch:
            for i in range(len(w["pts"]) - 1):
                total += haversine(w["pts"][i], w["pts"][i + 1])
        return total

    chains.sort(key=chain_len, reverse=True)
    return chains, chain_len


def merge_chains(chains, max_gap=0.6):
    """Join disconnected chains whose endpoints are within max_gap miles."""
    warnings = []

    def rev(ch):
        return [{**w, "nodes": w["nodes"][::-1], "pts": w["pts"][::-1]} for w in ch[::-1]]

    chains = [c[:] for c in chains]
    while len(chains) > 1:
        best = None
        for i in range(len(chains)):
            for j in range(i + 1, len(chains)):
                a, b = chains[i], chains[j]
                combos = [
                    (haversine(a[-1]["pts"][-1], b[0]["pts"][0]), 0),
                    (haversine(a[-1]["pts"][-1], b[-1]["pts"][-1]), 1),
                    (haversine(a[0]["pts"][0], b[0]["pts"][0]), 2),
                    (haversine(a[0]["pts"][0], b[-1]["pts"][-1]), 3),
                ]
                for d, mode in combos:
                    if d < max_gap and (best is None or d < best[0]):
                        best = (d, i, j, mode)
        if not best:
            break
        d, i, j, mode = best
        a, b = chains[i], chains[j]
        if mode == 0:
            new = a + b
        elif mode == 1:
            new = a + rev(b)
        elif mode == 2:
            new = rev(a) + b
        else:
            new = b + a
        if d > 0.06:
            warnings.append(f"Bridged a {d:.2f} mi gap in OSM road data.")
        chains[i] = new
        chains.pop(j)
    return chains, warnings


def flatten_chain(chain):
    """Returns pts, node_ids (aligned to pts), way_spans [(start_idx, end_idx, tags)]."""
    pts, node_ids, spans = [], [], []
    for w in chain:
        start = len(pts)
        for j, p in enumerate(w["pts"]):
            if pts and haversine(pts[-1], p) < 0.0005:
                if j < len(w["nodes"]):
                    node_ids[-1] = w["nodes"][j]
                continue
            pts.append(p)
            node_ids.append(w["nodes"][j] if j < len(w["nodes"]) else None)
        spans.append((start if start < len(pts) else len(pts) - 1, len(pts) - 1, w["tags"]))
    return pts, node_ids, spans


def _parse_mph(val):
    if not val:
        return None
    m = re.match(r"(\d+)", val)
    return int(m.group(1)) if m else None


def fetch_elevations(pts, cum, zero_mile, min_mile, max_mile, n=90):
    import hashlib
    import json as _json

    import requests

    from overpass_client import geocode_col

    idxs = [round(i * (len(pts) - 1) / (n - 1)) for i in range(min(n, len(pts)))]
    idxs = sorted(set(idxs))
    from region_cache import elevation_lookup
    cached_m = elevation_lookup([pts[i] for i in idxs])
    if cached_m is not None:
        elev = cached_m
    else:
        lats = ",".join(f"{pts[i][0]:.5f}" for i in idxs)
        lons = ",".join(f"{pts[i][1]:.5f}" for i in idxs)
        key = hashlib.sha256(("elev:" + lats + lons).encode()).hexdigest()
        hit = geocode_col.find_one({"_id": key})
        if hit:
            elev = _json.loads(hit["result"])
        else:
            elev = None
            for attempt in range(3):
                r = requests.get("https://api.open-meteo.com/v1/elevation",
                                 params={"latitude": lats, "longitude": lons}, timeout=20)
                if r.status_code == 429 and attempt < 2:
                    time.sleep(12 * (attempt + 1))
                    continue
                r.raise_for_status()
                elev = r.json()["elevation"]
                break
            geocode_col.replace_one({"_id": key}, {"_id": key, "result": _json.dumps(elev)}, upsert=True)
    out = []
    for k, i in enumerate(idxs):
        mile = round(cum[i] - zero_mile, 3)
        if min_mile - 0.5 <= mile <= max_mile + 0.5:
            out.append({"mile": mile, "ft": round(elev[k] * 3.28084)})
    return out


def extract_features(pts, cum, node_ids, spans, route_names, bbox):
    from region_cache import features_response
    data = features_response(bbox[0], bbox[1], bbox[2], bbox[3])
    if data is not None:
        want = []
        for el in data["elements"]:
            tags = el.get("tags") or {}
            if "highway" in tags and tags.get("name"):
                want.append(el)
            elif "waterway" in tags and tags.get("waterway") in ("river", "stream", "canal"):
                want.append(el)
            elif tags.get("amenity") == "hospital" or "aeroway" in tags or tags.get("leisure") == "park":
                want.append(el)
        data = {"elements": want}
    else:
        bb = f"({bbox[0]:.4f},{bbox[1]:.4f},{bbox[2]:.4f},{bbox[3]:.4f})"
        q = f"""[out:json][timeout:90];
(
  way["highway"]["name"]{bb};
  way["waterway"~"river|stream|canal"]{bb};
  node["amenity"="hospital"]{bb};
  way["amenity"="hospital"]{bb};
  node["aeroway"="aerodrome"]{bb};
  way["aeroway"="aerodrome"]{bb};
  way["leisure"="park"]["name"]{bb};
  node["leisure"="park"]["name"]{bb};
);
out body geom;"""
        data = overpass_query(q)
    node_mile = {}
    for i, nid in enumerate(node_ids):
        if nid is not None:
            node_mile[nid] = cum[i]

    features = []
    route_line = LineString([(p[1], p[0]) for p in pts])
    seen_intersections = []

    for el in data.get("elements", []):
        tags = el.get("tags", {})
        if el.get("type") == "way" and "highway" in tags and tags.get("name"):
            name = tags["name"]
            if name.lower() in route_names:
                continue
            shared = [n for n in el.get("nodes", []) if n in node_mile]
            if not shared:
                continue
            mile = min(node_mile[n] for n in shared)
            if any(d["label"] == name and abs(d["mile"] - mile) < 0.15 for d in seen_intersections):
                continue
            f = {"type": "intersection", "mile": mile, "label": name,
                 "major": tags.get("highway") in MAJOR_HWY}
            seen_intersections.append(f)
            features.append(f)
        elif el.get("type") == "way" and "waterway" in tags and el.get("geometry"):
            wline = LineString([(g["lon"], g["lat"]) for g in el["geometry"]])
            if not wline.intersects(route_line):
                continue
            inter = wline.intersection(route_line)
            pt = None
            if inter.geom_type == "Point":
                pt = inter
            elif hasattr(inter, "geoms") and len(inter.geoms):
                pt = list(inter.geoms)[0]
                if pt.geom_type != "Point":
                    pt = pt.representative_point()
            if pt is None:
                continue
            mile, _, _ = project_point(pts, cum, (pt.y, pt.x))
            label = tags.get("name") or tags.get("waterway", "stream").title()
            if any(f["type"] == "stream" and f["label"] == label and abs(f["mile"] - mile) < 0.1 for f in features):
                continue
            features.append({"type": "stream", "mile": mile, "label": label})
        elif ("amenity" in tags or "aeroway" in tags or "leisure" in tags) and tags:
            if el.get("type") == "node":
                lat, lon = el.get("lat"), el.get("lon")
            elif el.get("geometry"):
                geom = el["geometry"]
                lat = sum(g["lat"] for g in geom) / len(geom)
                lon = sum(g["lon"] for g in geom) / len(geom)
            else:
                c = el.get("center") or {}
                lat, lon = c.get("lat"), c.get("lon")
            if lat is None:
                continue
            mile, off, _ = project_point(pts, cum, (lat, lon))
            if off > 3:
                continue
            subtype = "hospital" if tags.get("amenity") == "hospital" else ("airport" if "aeroway" in tags else "park")
            label = tags.get("name") or subtype.title()
            if any(f["type"] == "asset" and f["label"] == label for f in features):
                continue
            features.append({"type": "asset", "subtype": subtype, "mile": mile, "label": label,
                             "offset_miles": round(off, 2)})

    # speed limit changes from route way tags
    cur = "__init__"
    for (si, ei, tags) in spans:
        mph = _parse_mph(tags.get("maxspeed"))
        if cur == "__init__":
            cur = mph
            continue
        if mph != cur:
            mile = cum[si]
            label = f"{mph} MPH" if mph is not None else "No speed data"
            features.append({"type": "speed", "mile": mile, "label": label, "mph": mph})
            cur = mph
    return features


def build_route(region, road_name, start_landmark=None, end_landmark=None, chain_index=None,
                start_point=None, end_point=None):
    warnings = []
    g_region = geocode(f"{region}, USA") or geocode(region)
    if not g_region:
        raise BuildError(f"Could not find region '{region}'. Try 'City, State'.")
    bb = g_region.get("boundingbox") or [g_region["lat"] - 0.2, g_region["lat"] + 0.2,
                                         g_region["lon"] - 0.2, g_region["lon"] + 0.2]
    bbox = _expand_bbox(bb, 0.3)

    ways = fetch_road_ways(road_name, bbox)
    if not ways:
        raise BuildError(f"No road matching '{road_name}' found near {region}. Check spelling or try the road's ref (e.g. 'AK-7').")

    # expand by dominant ref (same route continues under other street names)
    refs = [w["tags"].get("ref") for w in ways if w["tags"].get("ref")]
    if refs:
        from collections import Counter
        top_ref, cnt = Counter(refs).most_common(1)[0]
        if cnt >= max(2, 0.3 * len(ways)):
            from region_cache import highway_response
            cached = highway_response(bbox[0], bbox[1], bbox[2], bbox[3])
            if cached is not None:
                extra = {"elements": [el for el in cached["elements"]
                                      if (el.get("tags", {}).get("ref") or "") == top_ref]}
            else:
                bb = f"({bbox[0]:.4f},{bbox[1]:.4f},{bbox[2]:.4f},{bbox[3]:.4f})"
                q = f'[out:json][timeout:60];way["highway"]["ref"="{top_ref}"]{bb};out body geom;'
                try:
                    extra = overpass_query(q)
                except RuntimeError:
                    extra = {"elements": []}
            known = {w["id"] for w in ways}
            for el in extra.get("elements", []):
                if el.get("type") == "way" and el.get("geometry") and el["id"] not in known:
                    ways.append({"id": el["id"], "nodes": el.get("nodes", []),
                                 "pts": [(g["lat"], g["lon"]) for g in el["geometry"]],
                                 "tags": el.get("tags", {})})

    chains, chain_len = stitch_ways(ways)
    chains, gap_warnings = merge_chains(chains)
    warnings.extend(gap_warnings)
    chains.sort(key=chain_len, reverse=True)

    sizable = [i for i, c in enumerate(chains)
               if chain_len(c) >= max(1.0, 0.25 * chain_len(chains[0]))]
    if chain_index is not None and 0 <= chain_index < len(chains):
        chain = chains[chain_index]
    elif len(sizable) > 1 and start_point and start_point.get("lat") is not None:
        # a start pin disambiguates: pick the chain nearest the pin
        sp = (float(start_point["lat"]), float(start_point["lon"]))
        best_i, best_d = sizable[0], float("inf")
        for i in sizable[:6]:
            c_pts, _, _ = flatten_chain(chains[i])
            d = min((p[0] - sp[0]) ** 2 + (p[1] - sp[1]) ** 2 for p in c_pts[::5] or c_pts)
            if d < best_d:
                best_i, best_d = i, d
        chain = chains[best_i]
    elif len(sizable) > 1:
        candidates = []
        for i in sizable[:6]:
            c = chains[i]
            names = sorted({w["tags"].get("name") for w in c if w["tags"].get("name")})
            mid = c[len(c) // 2]["pts"][0]
            candidates.append({"index": i, "names": names, "length_miles": round(chain_len(c), 1),
                               "center": {"lat": round(mid[0], 4), "lon": round(mid[1], 4)}})
        return {"candidates": candidates, "region": region, "road_name": road_name}
    else:
        chain = chains[0]
    main_len = chain_len(chain)
    leftover = sum(chain_len(c) for idx, c in enumerate(chains) if c is not chain)
    if leftover > max(1.0, 0.2 * main_len):
        warnings.append(f"Road has disconnected OSM segments ({leftover:.1f} mi not connected). Rendering the longest continuous run ({main_len:.1f} mi).")

    pts, node_ids, spans = flatten_chain(chain)
    if len(pts) < 2:
        raise BuildError("Road geometry too short to render.")
    cum = cumulative_miles(pts)

    # zero point from start pin or landmark
    zero_mile, zero_label = 0.0, None
    if start_point and start_point.get("lat") is not None:
        zero_mile, off, _ = project_point(pts, cum, (float(start_point["lat"]), float(start_point["lon"])))
        zero_label = start_landmark or "Start pin"
        if off > 1.5:
            warnings.append(f"Start pin is {off:.1f} mi off the route; snapped to nearest point.")
    elif start_landmark:
        g = geocode(f"{start_landmark}, {region}") or geocode(start_landmark)
        if not g:
            raise BuildError(f"Could not geocode start landmark '{start_landmark}'.")
        zero_mile, off, _ = project_point(pts, cum, (g["lat"], g["lon"]))
        zero_label = start_landmark
        if off > 1.5:
            warnings.append(f"Start landmark '{start_landmark}' is {off:.1f} mi off the route; snapped to nearest point.")

    end_mile = None
    if end_point and end_point.get("lat") is not None:
        end_mile, off2, _ = project_point(pts, cum, (float(end_point["lat"]), float(end_point["lon"])))
        if off2 > 1.5:
            warnings.append(f"End pin is {off2:.1f} mi off the route; snapped to nearest point.")
    elif end_landmark:
        g2 = geocode(f"{end_landmark}, {region}") or geocode(end_landmark)
        if not g2:
            raise BuildError(f"Could not geocode end landmark '{end_landmark}'.")
        end_mile, off2, _ = project_point(pts, cum, (g2["lat"], g2["lon"]))
        if off2 > 1.5:
            warnings.append(f"End landmark '{end_landmark}' is {off2:.1f} mi off the route; snapped to nearest point.")
    if end_mile is not None and end_mile < zero_mile:
        pts = pts[::-1]
        node_ids = node_ids[::-1]
        total = cum[-1]
        cum = cumulative_miles(pts)
        n = len(pts)
        spans = [(n - 1 - e, n - 1 - s, t) for (s, e, t) in spans][::-1]
        zero_mile = total - zero_mile
        end_mile = total - end_mile

    route_names = {w["tags"].get("name", "").lower() for w in ways if w["tags"].get("name")}
    corridor_bb = (min(p[0] for p in pts) - 0.02, min(p[1] for p in pts) - 0.03,
                   max(p[0] for p in pts) + 0.02, max(p[1] for p in pts) + 0.03)
    features = extract_features(pts, cum, node_ids, spans, route_names, corridor_bb)

    min_mile = -zero_mile
    max_mile = (end_mile - zero_mile) if end_mile is not None else (cum[-1] - zero_mile)
    if end_mile is not None:
        min_mile = 0.0

    rel_features = []
    for f in features:
        rel = f["mile"] - zero_mile
        if rel < min_mile - 0.05 or rel > max_mile + 0.05:
            continue
        rel_features.append({**f, "id": str(uuid.uuid4())[:8], "mile": round(rel, 3)})
    rel_features.sort(key=lambda f: f["mile"])

    # direction labels from geometry around zero point
    def pt_at(mile_abs):
        for i in range(len(cum) - 1):
            if cum[i + 1] >= mile_abs:
                return pts[i]
        return pts[-1]

    zero_pt = pt_at(zero_mile)
    pos_dir = cardinal_label(bearing_deg(zero_pt, pts[-1])) if max_mile > 0.1 else ""
    neg_dir = cardinal_label(bearing_deg(zero_pt, pts[0])) if min_mile < -0.1 else ""

    # override with directional name prefixes (e.g. "North Tongass Highway")
    prefix_dir = {"north": "Northbound", "south": "Southbound", "east": "Eastbound", "west": "Westbound"}
    weights = {"neg": {}, "pos": {}}
    for (si, ei, tags) in spans:
        first = ((tags.get("name") or "").lower().split(" ") or [""])[0]
        d = prefix_dir.get(first)
        if not d:
            continue
        mid = (cum[si] + cum[ei]) / 2 - zero_mile
        side = "neg" if mid < 0 else "pos"
        weights[side][d] = weights[side].get(d, 0) + (cum[ei] - cum[si])
    if weights["neg"] and min_mile < -0.1:
        neg_dir = max(weights["neg"], key=weights["neg"].get)
    if weights["pos"] and max_mile > 0.1:
        pos_dir = max(weights["pos"], key=weights["pos"].get)

    if len(route_names) > 1:
        display_name = road_name.title() if road_name.islower() else road_name
    else:
        display_name = max(route_names, key=len).title() if route_names else road_name
    sample_step = max(1, len(pts) // 400)
    polyline = [{"lat": round(pts[i][0], 6), "lon": round(pts[i][1], 6), "mile": round(cum[i] - zero_mile, 3)}
                for i in range(0, len(pts), sample_step)]

    elevations = []
    try:
        elevations = fetch_elevations(pts, cum, zero_mile, min_mile, max_mile)
    except Exception:
        warnings.append("Elevation data unavailable for this route.")

    return {
        "road_name": display_name,
        "query_road_name": road_name,
        "region": region,
        "zero_label": zero_label or "Start",
        "end_label": end_landmark or ("End pin" if end_point else None),
        "has_start_pin": bool(start_point and start_point.get("lat") is not None),
        "has_end_pin": bool(end_point and end_point.get("lat") is not None),
        "min_mile": round(min_mile, 3),
        "max_mile": round(max_mile, 3),
        "total_miles": round(max_mile - min_mile, 2),
        "neg_direction": neg_dir,
        "pos_direction": pos_dir,
        "features": rel_features,
        "polyline": polyline,
        "elevations": elevations,
        "warnings": warnings,
    }
