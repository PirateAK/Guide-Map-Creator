"""Iteration 11 — Pin-based builds (strip start/end pins + area center pin).

Strip tests monkeypatch route_builder internals (Overpass is unreachable from this pod).
Area tests use the live /api/areas/build endpoint which is served by the ready offline
'Ketchikan (1 mi)' region.
"""
import os
import sys
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

# Load env + ensure backend package importable
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = BASE + "/api"


# ------------------------------- Strip pin logic (unit) -------------------------------
import route_builder  # noqa: E402


@pytest.fixture
def patched_route(monkeypatch):
    """Return a straight ~1 mile synthetic east-west road at ~lat 55.34."""
    # 1 deg lon ~ 63km here, so 0.015 deg ~ 1.05 km. Build 11 points along a line.
    base_lat = 55.3419
    base_lon = -131.6461
    npts = 51  # ~denser so projection snaps nicely
    pts = [{"lat": base_lat, "lon": base_lon + (i / (npts - 1)) * 0.03} for i in range(npts)]
    node_ids = list(range(1000, 1000 + npts))

    def fake_geocode(q):
        return {
            "lat": base_lat, "lon": base_lon,
            "boundingbox": [base_lat - 0.05, base_lat + 0.05, base_lon - 0.05, base_lon + 0.05],
            "display_name": q,
        }

    def fake_fetch_road_ways(road_name, bbox):
        return [{
            "id": 1,
            "nodes": node_ids,
            "pts": [(p["lat"], p["lon"]) for p in pts],
            "tags": {"name": road_name, "highway": "secondary"},
        }]

    def fake_extract_features(pts_, cum_, node_ids_, spans_, route_names_, bbox_):
        return []

    def fake_fetch_elevations(*a, **kw):
        return []

    monkeypatch.setattr(route_builder, "geocode", fake_geocode)
    monkeypatch.setattr(route_builder, "fetch_road_ways", fake_fetch_road_ways)
    monkeypatch.setattr(route_builder, "extract_features", fake_extract_features)
    monkeypatch.setattr(route_builder, "fetch_elevations", fake_fetch_elevations)
    return {"base_lat": base_lat, "base_lon": base_lon}


class TestStripPins:
    def test_start_and_end_pins_trim_route(self, patched_route):
        base_lat = patched_route["base_lat"]
        base_lon = patched_route["base_lon"]
        start = {"lat": base_lat, "lon": base_lon + 0.006}   # ~0.25 of full road
        end = {"lat": base_lat, "lon": base_lon + 0.018}     # ~0.60 of full road
        r = route_builder.build_route("Ketchikan, Alaska", "Fake Road",
                                      start_point=start, end_point=end)
        assert r["zero_label"] == "Start pin"
        assert r["end_label"] == "End pin"
        assert r["min_mile"] == 0.0
        # Total should be about 60%-25% = 35% of ~1.9mi ≈ 0.6-0.8 mi
        assert 0.3 < r["total_miles"] < 1.3
        assert abs(r["max_mile"] - r["total_miles"]) < 0.01
        # polyline mile ascending starting at 0
        miles = [p["mile"] for p in r["polyline"]]
        assert miles[0] == 0.0 or miles[0] < 0.05
        assert miles == sorted(miles)

    def test_reversed_pins_flip_route(self, patched_route):
        base_lat = patched_route["base_lat"]
        base_lon = patched_route["base_lon"]
        # swap: start is further along than end
        start = {"lat": base_lat, "lon": base_lon + 0.018}
        end = {"lat": base_lat, "lon": base_lon + 0.006}
        r = route_builder.build_route("Ketchikan, Alaska", "Fake Road",
                                      start_point=start, end_point=end)
        # Direction flipped — route should still be positive-length and ~same magnitude
        assert r["total_miles"] > 0.3
        assert r["min_mile"] == 0.0
        assert r["zero_label"] == "Start pin"
        assert r["end_label"] == "End pin"

    def test_start_pin_with_landmark_name_uses_name(self, patched_route):
        base_lat = patched_route["base_lat"]
        base_lon = patched_route["base_lon"]
        start = {"lat": base_lat, "lon": base_lon + 0.006}
        r = route_builder.build_route("Ketchikan, Alaska", "Fake Road",
                                      start_landmark="My Cabin",
                                      start_point=start, end_point=None)
        assert r["zero_label"] == "My Cabin"
        # No end pin → full remainder of road retained; min_mile is negative (behind start)
        assert r["min_mile"] < 0  # some portion exists before the start pin
        assert r["max_mile"] > 0
        assert r["end_label"] is None


# ------------------------------- Area center pin (live) -------------------------------
@pytest.fixture(scope="module")
def seed():
    requests.post(f"{API}/demo/seed")
    yield


class TestAreaCenterPin:
    def test_center_pin_empty_query_builds(self, seed):
        payload = {
            "region": "Ketchikan, Alaska",
            "mode": "downtown",
            "query": "",
            "center": {"lat": 55.3419, "lon": -131.6461},
            "radius_ft": 1000,
        }
        r = requests.post(f"{API}/areas/build", json=payload, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["title"] == "Selected Area"
        assert isinstance(d.get("roads"), list) and len(d["roads"]) > 0
        assert "area_id" in d

    def test_center_pin_with_query_uses_query_title(self, seed):
        payload = {
            "region": "Ketchikan, Alaska",
            "mode": "downtown",
            "query": "My Custom Spot",
            "center": {"lat": 55.3419, "lon": -131.6461},
            "radius_ft": 1000,
        }
        r = requests.post(f"{API}/areas/build", json=payload, timeout=120)
        assert r.status_code == 200
        assert r.json()["title"] == "My Custom Spot"

    def test_downtown_requires_query_or_center(self):
        payload = {"region": "Ketchikan, Alaska", "mode": "downtown", "query": ""}
        r = requests.post(f"{API}/areas/build", json=payload, timeout=30)
        # Validation error returned as 422 with the message
        assert r.status_code == 422
        assert "pin" in r.json()["detail"].lower() or "center" in r.json()["detail"].lower()

    def test_park_requires_query(self):
        payload = {
            "region": "Ketchikan, Alaska", "mode": "park", "query": "",
            "center": {"lat": 55.3419, "lon": -131.6461},
        }
        r = requests.post(f"{API}/areas/build", json=payload, timeout=30)
        assert r.status_code == 422
        assert "park" in r.json()["detail"].lower() or "name" in r.json()["detail"].lower()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v", "-s"]))
