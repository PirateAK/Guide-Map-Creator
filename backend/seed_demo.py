"""Seed the Tongass Highway (AK-7) demo: warms Overpass + geocode caches."""
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / '.env')

from route_builder import build_route

route = build_route("Ketchikan, Alaska", "Tongass Highway", "Ketchikan Creek", None)
print("road:", route["road_name"])
print("miles:", route["min_mile"], "to", route["max_mile"], "total", route["total_miles"])
print("neg_dir:", route["neg_direction"], "| pos_dir:", route["pos_direction"])
print("features:", len(route["features"]))
from collections import Counter
print(Counter(f["type"] for f in route["features"]))
print("warnings:", route["warnings"])
for f in route["features"][:12]:
    print(" ", round(f["mile"], 2), f["type"], f.get("label"))
