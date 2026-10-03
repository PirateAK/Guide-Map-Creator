"""Iteration 12: Reverse geocode endpoint + regression on default route listing."""
import os
import time
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "http://localhost:8001").rstrip("/")
API = f"{BASE_URL}/api"


class TestRevGeocode:
    def test_ketchikan_point(self):
        r = requests.post(f"{API}/revgeocode", json={"lat": 55.3419, "lon": -131.6461}, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "region" in data and "display_name" in data
        assert "Ketchikan" in data["region"], data
        assert "Alaska" in data["region"], data

    def test_cache_speedup(self):
        # second call for same point should be much faster (served from cache)
        t0 = time.time()
        r = requests.post(f"{API}/revgeocode", json={"lat": 55.3419, "lon": -131.6461}, timeout=30)
        dt = time.time() - t0
        assert r.status_code == 200
        # Cached call should be well under 2s (Nominatim typically >1s + 1s sleep)
        assert dt < 2.0, f"second call took {dt:.2f}s – cache may be broken"

    def test_invalid_body_422(self):
        r = requests.post(f"{API}/revgeocode", json={"lat": "x", "lon": -131.6}, timeout=15)
        assert r.status_code == 422

    def test_missing_fields_422(self):
        r = requests.post(f"{API}/revgeocode", json={"lat": 55.0}, timeout=15)
        assert r.status_code == 422

    def test_ocean_point_graceful(self):
        # Must NOT return 500 — either 404 or 200 with empty region
        r = requests.post(f"{API}/revgeocode", json={"lat": 0.0, "lon": -140.0}, timeout=60)
        assert r.status_code in (200, 404), f"got {r.status_code}: {r.text}"
        if r.status_code == 200:
            data = r.json()
            assert "region" in data


class TestRegression:
    def test_health(self):
        r = requests.get(f"{API}/health", timeout=10)
        assert r.status_code == 200

    def test_demo_project_exists(self):
        r = requests.get(f"{API}/projects/demo-project", timeout=15)
        assert r.status_code == 200, r.text
