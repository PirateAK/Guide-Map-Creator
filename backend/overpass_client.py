import hashlib
import json
import logging
import os
import time
from datetime import datetime, timezone

import requests

from db_conn import get_client_db

logger = logging.getLogger(__name__)

ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]

_client, _db = get_client_db()
cache_col = _db["overpass_cache"]
geocode_col = _db["geocode_cache"]


def overpass_query(q, use_cache=True):
    # v2: key versioned so empty responses cached before the remark-check fix are never reused
    key = hashlib.sha256(("v2:" + q).encode()).hexdigest()
    if use_cache:
        hit = cache_col.find_one({"_id": key})
        if hit:
            return json.loads(hit["response"])
    last_err = None
    for ep in ENDPOINTS:
        try:
            r = requests.post(ep, data={"data": q}, headers={"User-Agent": "GuideMapCreator/1.0"}, timeout=90)
            if r.status_code == 200:
                data = r.json()
                remark = (data.get("remark") or "").lower()
                if "runtime error" in remark or "timed out" in remark:
                    # Overpass returns HTTP 200 with a remark when the query dies server-side.
                    # Treating that as success stores empty map data — never cache it.
                    last_err = f"server overloaded ({data.get('remark', '')[:80]})"
                    continue
                cache_col.replace_one(
                    {"_id": key},
                    {"_id": key, "response": json.dumps(data), "created_at": datetime.now(timezone.utc).isoformat()},
                    upsert=True,
                )
                return data
            last_err = f"HTTP {r.status_code}"
            if r.status_code == 429:
                time.sleep(3)
        except Exception as e:
            last_err = str(e)
    raise RuntimeError(f"Overpass API unavailable: {last_err}")


def revgeocode(lat, lon, use_cache=True):
    """Nominatim reverse geocode -> {'region': 'City, State', 'display_name': ...} or None."""
    key = hashlib.sha256(f"rev:{round(lat, 3)},{round(lon, 3)}".encode()).hexdigest()
    if use_cache:
        hit = geocode_col.find_one({"_id": key})
        if hit:
            return hit.get("result")
    geo = _nominatim()
    loc = _nominatim_call(lambda: geo.reverse((lat, lon), exactly_one=True, zoom=10))
    result = None
    if loc:
        a = (loc.raw or {}).get("address", {})
        city = a.get("city") or a.get("town") or a.get("village") or a.get("municipality") or a.get("county") or ""
        state = a.get("state") or ""
        region = ", ".join([x for x in (city, state) if x])
        result = {"region": region, "display_name": loc.address}
    geocode_col.replace_one({"_id": key}, {"_id": key, "result": result}, upsert=True)
    time.sleep(1)
    return result


def _nominatim(user_agent="GuideMapCreator/1.23 (guide-map-creator app; contact via emergent.sh)"):
    from geopy.geocoders import Nominatim
    return Nominatim(user_agent=user_agent, timeout=20)


def _nominatim_call(fn):
    """Run a Nominatim call politely: retry on rate-limit/unavailable, raise clean RuntimeError on failure."""
    from geopy.exc import GeocoderRateLimited, GeocoderUnavailable, GeocoderTimedOut, GeocoderServiceError
    last = None
    for wait in (0, 2, 5):
        if wait:
            time.sleep(wait)
        try:
            return fn()
        except GeocoderRateLimited as e:
            last = e
        except (GeocoderUnavailable, GeocoderTimedOut) as e:
            last = e
        except GeocoderServiceError as e:
            last = e
    raise RuntimeError(f"Place lookup service is busy right now ({type(last).__name__}). Wait a minute and try again.")


def revgeocode_road(lat, lon, use_cache=True):
    """Nominatim reverse at street zoom -> {'road': ..., 'region': ...} or None."""
    key = hashlib.sha256(f"revroad:{round(lat, 5)},{round(lon, 5)}".encode()).hexdigest()
    if use_cache:
        hit = geocode_col.find_one({"_id": key})
        if hit:
            return hit.get("result")
    geo = _nominatim()
    loc = _nominatim_call(lambda: geo.reverse((lat, lon), exactly_one=True, zoom=17))
    result = None
    if loc:
        a = (loc.raw or {}).get("address", {})
        road = a.get("road") or ""
        city = a.get("city") or a.get("town") or a.get("village") or a.get("municipality") or a.get("county") or ""
        state = a.get("state") or ""
        region = ", ".join(x for x in (city, state) if x)
        result = {"road": road, "region": region}
    geocode_col.replace_one({"_id": key}, {"_id": key, "result": result}, upsert=True)
    time.sleep(1)
    return result


def geocode(query, use_cache=True):
    """Nominatim geocode. Returns dict with lat, lon, display_name, boundingbox or None."""
    key = hashlib.sha256(("geo:" + query.lower().strip()).encode()).hexdigest()
    if use_cache:
        hit = geocode_col.find_one({"_id": key})
        if hit:
            return hit.get("result")
    geo = _nominatim()
    loc = _nominatim_call(lambda: geo.geocode(query, country_codes="us", exactly_one=True))
    result = None
    if loc:
        result = {
            "lat": float(loc.latitude),
            "lon": float(loc.longitude),
            "display_name": loc.address,
            "boundingbox": [float(x) for x in loc.raw.get("boundingbox", [])],
        }
    geocode_col.replace_one({"_id": key}, {"_id": key, "result": result}, upsert=True)
    time.sleep(1)
    return result
