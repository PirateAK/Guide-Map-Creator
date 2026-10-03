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

_elev_bin_cache = {}
_active = set()


class StopPreload(Exception):
    def __init__(self, action):
        self.action = action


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

PHASES = [
    ("hw", "Roads & trails", [HW_CLAUSES], 2, 40, True),
    ("other", "Places & water", [WATER_CLAUSES, AMEN_CLAUSES, TOUR_CLAUSES], 42, 20, False),
    ("bld", "Buildings", [BLD_CLAUSES], 62, 18, True),
]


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


def _update(rid, **fields):
    db.regions.update_one({"_id": rid}, {"$set": fields})


def _check_control(rid):
    r = db.regions.find_one({"_id": rid}) or {}
    if r.get("control") in ("pause", "cancel"):
        raise StopPreload(r["control"])


def _fetch_tile(clauses_fn, tile, rid, retries=3):
    bb = f"({tile[0]:.4f},{tile[1]:.4f},{tile[2]:.4f},{tile[3]:.4f})"
    q = f"[out:json][timeout:120];({clauses_fn(bb)});out body geom;"
    last = None
    for attempt in range(retries):
        try:
            return overpass_query(q).get("elements", [])
        except RuntimeError as exc:
            last = exc
            for _ in range(8 * (attempt + 1)):
                time.sleep(1)
                _check_control(rid)
    raise RuntimeError(f"Map server kept timing out: {last}")


def _store_batch(rid, prefix, seq, batch):
    doc = {"_id": f"{rid}:{prefix}:{seq}", "rid": rid, "kind": prefix, "items": batch}
    db.region_data.replace_one({"_id": doc["_id"]}, doc, upsert=True)
    return len(json.dumps(batch))


def _clear_data(rid):
    for d in list(db.region_data.find({"rid": rid})):
        db.region_data.delete_one({"_id": d["_id"]})
    _elev_bin_cache.pop(rid, None)


def _dedup(items):
    return list({(e["type"], e["id"]): e for e in items}.values())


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


def _fetch_elev_batch(rid, batch):
    """One Open-Meteo call (<=100 pts) with 429-aware backoff. Pause/Cancel stay responsive."""
    import requests
    lats = ",".join(f"{p[0]:.5f}" for p in batch)
    lons = ",".join(f"{p[1]:.5f}" for p in batch)
    last = None
    for attempt in range(5):
        try:
            r = requests.get("https://api.open-meteo.com/v1/elevation",
                             params={"latitude": lats, "longitude": lons}, timeout=25)
            if r.status_code == 429:
                last = "elevation server rate limit (HTTP 429)"
                wait = 20 * (attempt + 1)
                _update(rid, step=f"Elevation grid \u2014 server busy, waiting {wait}s\u2026")
                for _ in range(wait):
                    time.sleep(1)
                    _check_control(rid)
                continue
            r.raise_for_status()
            vals = r.json()["elevation"]
            _update(rid, step="Elevation grid")
            return vals
        except requests.RequestException as exc:
            last = str(exc)[:120]
            for _ in range(5):
                time.sleep(1)
                _check_control(rid)
    raise RuntimeError(
        f"Elevation service kept refusing requests ({last}). "
        "Your progress is saved \u2014 wait a few minutes, then hit Resume to finish this region.")


def run_preload(rid):
    _active.add(rid)
    try:
        region = db.regions.find_one({"_id": rid})
        b = region["bbox"]
        tiles = _tiles(b["s"], b["w"], b["n"], b["e"])
        ckpt = region.get("ckpt")
        if not ckpt:
            _clear_data(rid)
            ckpt = {"phase": 0, "unit": 0, "seq": {}, "size": 0}
        size = ckpt.get("size", 0)

        for pi, (prefix, step_name, fns, p0, pspan, ways_only) in enumerate(PHASES):
            if ckpt["phase"] > pi:
                continue
            units = [(fn, t) for fn in fns for t in tiles]
            nu = len(units)
            start = ckpt["unit"] if ckpt["phase"] == pi else 0
            seq = ckpt["seq"].get(prefix, 0)
            _update(rid, step=step_name, progress=p0 + int(pspan * start / nu))
            for ui in range(start, nu):
                _check_control(rid)
                els = _fetch_tile(units[ui][0], units[ui][1], rid)
                keep = [e for e in els if e.get("type") == "way"] if ways_only else els
                if keep:
                    size += _store_batch(rid, prefix, seq, [_slim(e) for e in keep])
                    seq += 1
                ckpt = {"phase": pi, "unit": ui + 1, "seq": {**ckpt["seq"], prefix: seq}, "size": size}
                _update(rid, ckpt=ckpt, size_bytes=size, progress=p0 + int(pspan * (ui + 1) / nu))
            ckpt = {"phase": pi + 1, "unit": 0, "seq": ckpt["seq"], "size": size}
            _update(rid, ckpt=ckpt)

        import requests  # noqa: F401
        want_elev = region.get("include_elevation", True)
        hw = None
        if want_elev:
            _update(rid, step="Elevation grid", progress=82)
            hw = _dedup(_load(rid, "hw"))
            samples = _sample_elevation_points(hw)
            nb = math.ceil(len(samples) / 100) if samples else 0
            for bi in range(ckpt["seq"].get("elev", 0), nb):
                _check_control(rid)
                batch = samples[bi * 100:(bi + 1) * 100]
                vals = _fetch_elev_batch(rid, batch)
                rows = [[round(batch[k][0], 5), round(batch[k][1], 5), vals[k]] for k in range(len(batch))]
                size += _store_batch(rid, "elev", bi, rows)
                ckpt = {"phase": 3, "unit": 0, "seq": {**ckpt["seq"], "elev": bi + 1}, "size": size}
                _update(rid, ckpt=ckpt, size_bytes=size, progress=82 + int(16 * (bi + 1) / nb))
                if bi + 1 < nb:
                    time.sleep(1.5)
                    _check_control(rid)
            _elev_bin_cache.pop(rid, None)
        if hw is None:
            hw = _dedup(_load(rid, "hw"))

        counts = {"roads": len(hw),
                  "places": len(_dedup(_load(rid, "other"))),
                  "buildings": len(_dedup(_load(rid, "bld"))),
                  "elevation_samples": len(_load(rid, "elev"))}
        if counts["roads"] == 0:
            _update(rid, status="error", step="Failed", counts=counts, size_bytes=size,
                    ckpt=None, control=None,
                    error="Map servers returned no road data for this area (they were likely overloaded). "
                          "Wait a few minutes, then hit Resume to retry.")
            logger.warning("Region %s finished with zero roads — marked error, ckpt reset", rid)
            return
        _update(rid, status="ready", step="Done", progress=100, size_bytes=size,
                counts=counts, ckpt=None, control=None, error="")
        logger.info("Region %s preloaded: %s", rid, counts)
    except StopPreload as sp:
        if sp.action == "cancel":
            delete_region(rid)
            logger.info("Region %s canceled", rid)
        else:
            _update(rid, status="paused", step="Paused", control=None)
            logger.info("Region %s paused", rid)
    except Exception as exc:
        logger.exception("Preload failed for %s", rid)
        _update(rid, status="error", error=str(exc)[:300], step="Failed", control=None)
    finally:
        _active.discard(rid)


def start_preload(rid):
    if rid in _active:
        return False
    _active.add(rid)
    threading.Thread(target=run_preload, args=(rid,), daemon=True).start()
    return True


def request_pause(rid):
    if rid in _active:
        _update(rid, control="pause", step="Pausing\u2026")
    else:
        _update(rid, status="paused", step="Paused", control=None)


def request_resume(rid):
    _update(rid, status="loading", control=None, error="", step="Resuming\u2026")
    start_preload(rid)


def request_cancel(rid):
    if rid in _active:
        _update(rid, control="cancel", step="Canceling\u2026")
    else:
        delete_region(rid)


def delete_region(rid):
    db.regions.delete_one({"_id": rid})
    _clear_data(rid)


def make_region_doc(rid, name, lat, lon, radius_miles, place="", include_elevation=True):
    dlat = radius_miles / 69.0
    dlon = dlat / max(0.2, math.cos(math.radians(lat)))
    return {"_id": rid, "name": name, "place": place, "lat": lat, "lon": lon, "radius_miles": radius_miles,
            "include_elevation": bool(include_elevation),
            "bbox": {"s": lat - dlat, "w": lon - dlon, "n": lat + dlat, "e": lon + dlon},
            "status": "loading", "progress": 0, "step": "Queued", "size_bytes": 0, "counts": {},
            "error": "", "created_at": datetime.now(timezone.utc).isoformat()}


def _fix_stale():
    """Threads die on restart: any region still 'loading' becomes resumable 'paused'."""
    try:
        for r in list(db.regions.find()):
            if r.get("status") == "loading":
                _update(r["_id"], status="paused", step="Paused (app restarted)", control=None)
    except Exception:
        pass


_fix_stale()


# ---------- export / import (region packs) ----------

def export_region(rid):
    r = db.regions.find_one({"_id": rid})
    if not r or r.get("status") != "ready":
        return None
    chunks = [{"id": d["_id"], "kind": d["kind"], "items": d["items"]}
              for d in db.region_data.find({"rid": rid})]
    region = {k: v for k, v in r.items() if k not in ("ckpt", "control")}
    return {"format": "gmc-region-pack", "version": 1, "region": region, "chunks": chunks}


def import_region(region, chunks):
    rid = region.get("_id") or region.get("id")
    if not rid or not region.get("bbox"):
        raise ValueError("Not a valid region pack file.")
    delete_region(rid)
    doc = {**region, "_id": rid, "status": "ready", "progress": 100, "step": "Done",
           "control": None, "ckpt": None, "error": ""}
    doc.pop("id", None)
    db.regions.replace_one({"_id": rid}, doc, upsert=True)
    for ch in chunks:
        db.region_data.replace_one({"_id": ch["id"]},
                                   {"_id": ch["id"], "rid": rid, "kind": ch["kind"], "items": ch["items"]},
                                   upsert=True)
    return rid, doc.get("name", "Region")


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
    els, seen = [], set()
    for p in prefixes:
        for el in _load(rid, p):
            k = (el["type"], el["id"])
            if k in seen:
                continue
            seen.add(k)
            if _in_bbox(el, s, w, n, e):
                els.append(el)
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
