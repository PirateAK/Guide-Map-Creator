import hashlib
import json
import logging
import os
import time
from datetime import datetime, timezone

import requests
from pymongo import MongoClient

logger = logging.getLogger(__name__)

ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]

_client = MongoClient(os.environ["MONGO_URL"])
_db = _client[os.environ["DB_NAME"]]
cache_col = _db["overpass_cache"]
geocode_col = _db["geocode_cache"]


def overpass_query(q, use_cache=True):
    key = hashlib.sha256(q.encode()).hexdigest()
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


def geocode(query, use_cache=True):
    """Nominatim geocode. Returns dict with lat, lon, display_name, boundingbox or None."""
    key = hashlib.sha256(("geo:" + query.lower().strip()).encode()).hexdigest()
    if use_cache:
        hit = geocode_col.find_one({"_id": key})
        if hit:
            return hit.get("result")
    from geopy.geocoders import Nominatim

    geo = Nominatim(user_agent="guide-map-creator/1.0", timeout=20)
    loc = geo.geocode(query, country_codes="us", exactly_one=True)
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
