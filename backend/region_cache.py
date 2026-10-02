import json
import logging
import math
import threading
import time
from datetime import datetime, timezone

from db_conn import get_client_db
from overpass_client import overpass_query

logger = logging.getLogger(__name__)
_, db = get_client_db()

CHUNK = 2500
_elev_bin_cache = {}


def _tiles(s, w, n, e, max_side=0.075):
    lat_steps = max(1, math.ceil((n - s) / max_side))
    lon_side = max_side / max(0.2, math.cos(math.radians((s + n) / 2)))
    lon_steps = max(1, math.ceil((e - w) / lon_side))
    out = []
    for i in range(lat_steps):
        for j in range(lon_steps):
            out.append((s + i * (n - s) / lat_steps, w + j * (e - w) / lon_steps,
                        s + (i + 1) * (n - s) / lat_steps, w + (j + 1) * (e - w) / lon_steps))
    return out


def _fetch_tile(clauses_fn, tile, retries=3):
    bb = f"({tile[0]:.4f},{tile[1]:.4f},{tile[2]:.4f},{tile[3]:.4f})"
    q = f"[out:json][timeout:120];({clauses_fn(bb)});out body geom;"
    last = None
    for attempt in range(retries):
        try:
            return overpass_query(q).get("elements", [])
        except RuntimeError as exc:
            last = exc
            time.sleep(8 * (attempt + 1))
    raise RuntimeError(f"Map server kept timing out: {last}")

HW_CLAUSES = lambda bb: f'way["highway"]{bb};'
WATER_CLAUSES = lambda bb: f'way["waterway"~"river|stream|canal"]{bb};way["natural"="water"]{bb};'
AMEN_CLAUSES = lambda bb: (
    f'node["amenity"~"^(fuel|restaurant|cafe|fast_food|bar|pub|ice_cream|toilets|parking|drinking_water|'
    f'shelter|hospital|clinic|pharmacy|doctors|police|fire_station|bank|atm)$"]{bb};'
    f'way["amenity"~"^(hospital|parking)$"]{bb};'
    f'node["highway"~"^(rest_area|trailhead)$"]{bb};'
)
TOUR_CLAUSES = lambda bb: (
    f'node["tourism"]{bb};'
    f'way["tourism"~"^(hotel|motel|guest_house|hostel|chalet|camp_site|caravan_site|museum|gallery|attraction)$"]{bb};'
    f'way["leisure"~"park|nature_reserve|recreation_ground|garden"]{bb};'
    f'node["leisure"~"^(park|picnic_table)$"]{bb};'
    f'node["shop"]{bb};way["shop"]["name"]{bb};'
    f'node["aeroway"="aerodrome"]{bb};way["aeroway"="aerodrome"]{bb};'
)
BLD_CLAUSES = lambda bb: f'way["building"]{bb};'


def _slim(el):
    out = {"type": el["type"], "id": el["id"]}
    if el.get("tags"):
        out["tags"] = el["tags"]
    if el["type"] == "node":
        out["lat"] = el.get("lat")
        out["lon"] = el.get("lon")
    else:
        if el.get("nodes"):
            out["nodes"] = el["nodes"]
        if el.get("geometry"):
            out["geometry"] = [{"lat": round(g["lat"], 6), "lon": round(g["lon"], 6)} for g in el["geometry"]]
    return out


def _store_chunks(rid, prefix, elements):
    size = 0
    for i in range(0, max(1, len(elements)), CHUNK):
        batch = elements[i:i + CHUNK]
        doc = {"_id": f"{rid}:{prefix}:{i // CHUNK}", "rid": rid, "kind": prefix, "items": batch}
        size += len(json.dumps(batch))
        db.region_data.replace_one({"_id": doc["_id"]}, doc, upsert=True)
    return size


def _update(rid, **fields):
    db.regions.update_one({"_id": rid}, {"$set": fields})


def _sample_elevation_points(hw_elements, max_samples=4200):
    seen, samples = set(), []
    for el in hw_elements:
        geom = el.get("geometry") or []
        for g in geom[::3]:
            key = (round(g["lat"] / 0.0014), round(g["lon"] / 0.0014))
            if key in seen:
                continue
            seen.add(key)
            samples.append((g["lat"], g["lon"]))
            if len(samples) >= max_samples:
                return samples
    return samples


def _fetch_elevations(samples):
    import requests
    out = []
    for i in range(0, len(samples), 100):
        batch = samples[i:i + 100]
        lats = ",".join(f"{p[0]:.5f}" for p in batch)
        lons = ",".join(f"{p[1]:.5f}" for p in batch)
        for attempt in range(3):
            try:
                r = requests.get("https://api.open-meteo.com/v1/elevation",
                                 params={"latitude": lats, "longitude": lons}, timeout=25)
                r.raise_for_status()
                vals = r.json()["elevation"]
                out.extend([round(batch[k][0], 5), round(batch[k][1], 5), vals[k]] for k in range(len(batch)))
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(4)
    return out


def run_preload(rid):
    try:
        region = db.regions.find_one({"_id": rid})
        b = region["bbox"]
        tiles = _tiles(b["s"], b["w"], b["n"], b["e"])
        nt = len(tiles)
        size = 0
        counts = {}

        _update(rid, step="Roads & trails", progress=2)
        hw = []
        for i, t in enumerate(tiles):
            hw.extend(_fetch_tile(HW_CLAUSES, t))
            _update(rid, progress=2 + int(38 * (i + 1) / nt))
        hw = [_slim(e) for e in {e["id"]: e for e in hw if e.get("type") == "way"}.values()]
        size += _store_chunks(rid, "hw", hw)
        counts["roads"] = len(hw)

        _update(rid, step="Places & water", progress=42)
        other = []
        subs = [WATER_CLAUSES, AMEN_CLAUSES, TOUR_CLAUSES]
        total_sub = len(subs) * nt
        done_sub = 0
        for fn in subs:
            for t in tiles:
                other.extend(_fetch_tile(fn, t))
                done_sub += 1
                _update(rid, progress=42 + int(18 * done_sub / total_sub))
        dedup = {(e["type"], e["id"]): e for e in other}
        other = [_slim(e) for e in dedup.values()]
        size += _store_chunks(rid, "other", other)
        counts["places"] = len(other)

        _update(rid, step="Buildings", progress=62)
        bld = []
        for i, t in enumerate(tiles):
            bld.extend(_fetch_tile(BLD_CLAUSES, t))
            _update(rid, progress=62 + int(16 * (i + 1) / nt))
        bld = [_slim(e) for e in {e["id"]: e for e in bld if e.get("type") == "way"}.values()]
        size += _store_chunks(rid, "bld", bld)
        counts["buildings"] = len(bld)

        _update(rid, step="Elevation grid", progress=80)
        samples = _sample_elevation_points(hw)
        elev = _fetch_elevations(samples) if samples else []
        size += _store_chunks(rid, "elev", elev)
        counts["elevation_samples"] = len(elev)
        _elev_bin_cache.pop(rid, None)

        _update(rid, status="ready", step="Done", progress=100, size_bytes=size, counts=counts)
        logger.info("Region %s preloaded: %s", rid, counts)
    except Exception as exc:
        logger.exception("Preload failed for %s", rid)
        _update(rid, status="error", error=str(exc)[:300], step="Failed")


def start_preload(rid):
    threading.Thread(target=run_preload, args=(rid,), daemon=True).start()


def delete_region(rid):
    db.regions.delete_one({"_id": rid})
    for d in list(db.region_data.find({"rid": rid})):
        db.region_data.delete_one({"_id": d["_id"]})


def make_region_doc(rid, name, lat, lon, radius_miles, place=""):
    dlat = radius_miles / 69.0
    dlon = dlat / max(0.2, math.cos(math.radians(lat)))
    return {"_id": rid, "name": name, "place": place, "lat": lat, "lon": lon, "radius_miles": radius_miles,
            "bbox": {"s": lat - dlat, "w": lon - dlon, "n": lat + dlat, "e": lon + dlon},
            "status": "loading", "progress": 0, "step": "Queued", "size_bytes": 0, "counts": {},
            "error": "", "created_at": datetime.now(timezone.utc).isoformat()}


# ---------- serving ----------

def covering_region(s, w, n, e, min_cover=0.9):
    qarea = max(1e-12, (n - s) * (e - w))
    cx, cy = (s + n) / 2, (w + e) / 2
    for r in db.regions.find():
        if r.get("status") != "ready":
            continue
        b = r["bbox"]
        if not (b["s"] <= cx <= b["n"] and b["w"] <= cy <= b["e"]):
            continue
        is_ = max(s, b["s"])
        in_ = min(n, b["n"])
        iw = max(w, b["w"])
        ie = min(e, b["e"])
        if in_ <= is_ or ie <= iw:
            continue
        if ((in_ - is_) * (ie - iw)) / qarea >= min_cover:
            return r["_id"]
    return None


def _load(rid, prefix):
    items = []
    i = 0
    while True:
        d = db.region_data.find_one({"_id": f"{rid}:{prefix}:{i}"})
        if not d:
            break
        items.extend(d["items"])
        i += 1
    return items


def _in_bbox(el, s, w, n, e):
    if el["type"] == "node":
        return el.get("lat") is not None and s <= el["lat"] <= n and w <= el["lon"] <= e
    for g in el.get("geometry") or []:
        if s <= g["lat"] <= n and w <= g["lon"] <= e:
            return True
    return False


def _response(rid, prefixes, s, w, n, e):
    els = []
    for p in prefixes:
        els.extend(el for el in _load(rid, p) if _in_bbox(el, s, w, n, e))
    return {"elements": els, "from_region_cache": rid}


def highway_response(s, w, n, e, min_cover=0.5):
    rid = covering_region(s, w, n, e, min_cover)
    return _response(rid, ["hw"], s, w, n, e) if rid else None


def content_response(s, w, n, e):
    rid = covering_region(s, w, n, e)
    return _response(rid, ["hw", "other"], s, w, n, e) if rid else None


def buildings_response(s, w, n, e):
    rid = covering_region(s, w, n, e)
    return _response(rid, ["bld"], s, w, n, e) if rid else None


def pois_response(s, w, n, e, min_cover=0.75):
    rid = covering_region(s, w, n, e, min_cover)
    return _response(rid, ["other"], s, w, n, e) if rid else None


def features_response(s, w, n, e, min_cover=0.6):
    rid = covering_region(s, w, n, e, min_cover)
    return _response(rid, ["hw", "other"], s, w, n, e) if rid else None


def elevation_lookup(points):
    """points: [(lat, lon)]. Returns elevations in meters if a ready region covers all, else None."""
    if not points:
        return None
    s = min(p[0] for p in points)
    n = max(p[0] for p in points)
    w = min(p[1] for p in points)
    e = max(p[1] for p in points)
    rid = covering_region(s - 1e-4, w - 1e-4, n + 1e-4, e + 1e-4, min_cover=0.95)
    if not rid:
        return None
    bins = _elev_bin_cache.get(rid)
    if bins is None:
        bins = {}
        for lat, lon, m in _load(rid, "elev"):
            bins[(round(lat / 0.0014), round(lon / 0.0014))] = (lat, lon, m)
        _elev_bin_cache[rid] = bins
    if not bins:
        return None
    out = []
    for lat, lon in points:
        kx, ky = round(lat / 0.0014), round(lon / 0.0014)
        best = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                hit = bins.get((kx + dx, ky + dy))
                if hit:
                    d = (hit[0] - lat) ** 2 + (hit[1] - lon) ** 2
                    if best is None or d < best[0]:
                        best = (d, hit[2])
        if best is None or best[0] > (0.0035 ** 2):
            return None
        out.append(best[1])
    return out
