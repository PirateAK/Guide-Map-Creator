"""Iteration 14 - test preload 502 wrap + background build jobs (routes/areas)."""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "http://localhost:8001").rstrip("/")
API = f"{BASE_URL}/api"


def _poll_job(jid, timeout=300):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        r = requests.get(f"{API}/jobs/{jid}", timeout=30)
        assert r.status_code == 200, r.text
        last = r.json()
        if last.get("status") != "running":
            return last
        time.sleep(2.5)
    return last


# -------- Pre-load bug --------
class TestPreload:
    def test_preload_valid_place_returns_200(self):
        r = requests.post(f"{API}/regions/preload",
                          json={"place": "Ketchikan, Alaska", "radius_miles": 1,
                                "include_elevation": False}, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "id" in d and d.get("status") == "loading"
        # Poll regions a couple times - must not 500
        for _ in range(3):
            lr = requests.get(f"{API}/regions", timeout=30)
            assert lr.status_code == 200
            time.sleep(2)

    def test_preload_invalid_place_returns_422(self):
        r = requests.post(f"{API}/regions/preload",
                          json={"place": "zzzzqqqq", "radius_miles": 1},
                          timeout=60)
        assert r.status_code == 422, r.text
        assert "detail" in r.json()


# -------- Background area build job --------
class TestAreaBuildJob:
    def test_area_build_start_and_poll(self):
        r = requests.post(f"{API}/areas/build/start",
                          json={"region": "Ketchikan, Alaska", "mode": "downtown",
                                "query": "", "radius_ft": 1500,
                                "include_buildings": True,
                                "center": {"lat": 55.3422, "lon": -131.6461}},
                          timeout=30)
        assert r.status_code == 200, r.text
        jid = r.json()["job_id"]
        final = _poll_job(jid, timeout=300)
        assert final["status"] == "done", f"job final: {final}"
        assert "area_id" in final["result"]


# -------- Background strip build job --------
class TestStripBuildJob:
    def test_strip_build_start_and_poll(self):
        r = requests.post(f"{API}/routes/build/start",
                          json={"region": "Ketchikan, Alaska",
                                "road_name": "Tongass Highway",
                                "start_point": {"lat": 55.3480, "lon": -131.673},
                                "end_point": {"lat": 55.3320, "lon": -131.625}},
                          timeout=30)
        assert r.status_code == 200, r.text
        jid = r.json()["job_id"]
        final = _poll_job(jid, timeout=300)
        assert final["status"] == "done", f"job final: {final}"
        res = final["result"]
        # may be route or candidates - should have total_miles if route built
        if "total_miles" in res:
            assert 2.0 < res["total_miles"] < 3.0


# -------- Job error propagation + 404 --------
class TestJobErrors:
    def test_strip_build_imaginary_road_errors(self):
        r = requests.post(f"{API}/routes/build/start",
                          json={"region": "Ketchikan, Alaska",
                                "road_name": "Zzz Imaginary Rd"},
                          timeout=30)
        assert r.status_code == 200
        jid = r.json()["job_id"]
        final = _poll_job(jid, timeout=120)
        assert final["status"] == "error", f"final: {final}"
        assert final.get("code") == 422
        assert isinstance(final.get("error"), str) and len(final["error"]) > 0

    def test_nonexistent_job_returns_404(self):
        r = requests.get(f"{API}/jobs/nonexistent-id-xyz", timeout=15)
        assert r.status_code == 404
