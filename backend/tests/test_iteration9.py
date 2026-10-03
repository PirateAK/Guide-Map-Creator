"""Iteration 9 tests:
- FIX 1: Open-Meteo 429-aware elevation backoff in region_cache._fetch_elev_batch
- FIX 2: Overpass remark rejection + v2 cache key in overpass_client.overpass_query
- FIX 3: Zero-roads guard in region_cache.run_preload
- Regressions: /api/regions, Ketchikan ready counts, /api/pages for demo route, region export
"""
import hashlib
import json
import os
import sys
import uuid

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"

sys.path.insert(0, "/app/backend")

import region_cache  # noqa: E402
import overpass_client  # noqa: E402


# ------------------------------- FIX 1 -------------------------------
class TestElevation429Backoff:
    def test_retries_then_succeeds_on_200(self, monkeypatch):
        rid = f"TEST_elev_{uuid.uuid4().hex[:8]}"
        region_cache.db.regions.replace_one({"_id": rid}, {"_id": rid}, upsert=True)

        class Resp:
            def __init__(self, status, payload=None):
                self.status_code = status
                self._payload = payload

            def json(self):
                return self._payload

            def raise_for_status(self):
                if self.status_code >= 400:
                    raise requests.HTTPError(f"HTTP {self.status_code}")

        calls = {"n": 0}

        def fake_get(url, params=None, timeout=None):
            calls["n"] += 1
            if calls["n"] <= 2:
                return Resp(429)
            return Resp(200, {"elevation": [1.0, 2.0, 3.0]})

        sleeps = []
        monkeypatch.setattr(region_cache.time, "sleep", lambda s: sleeps.append(s))
        import requests as _rq
        monkeypatch.setattr(_rq, "get", fake_get)

        vals = region_cache._fetch_elev_batch(rid, [(1, 2), (1.1, 2.1), (1.2, 2.2)])
        assert vals == [1.0, 2.0, 3.0]
        assert calls["n"] == 3

        # Verify a "server busy" step was written during backoff waits
        doc = region_cache.db.regions.find_one({"_id": rid})
        # the final _update sets step="Elevation grid", so instead look at any update by using history approach:
        # Here we at least verify total sleep count accumulated (20s + 40s = 60s of 1-s sleeps)
        assert sum(1 for s in sleeps if s == 1) >= 60

        region_cache.db.regions.delete_one({"_id": rid})

    def test_server_busy_step_set_during_wait(self, monkeypatch):
        rid = f"TEST_elev_{uuid.uuid4().hex[:8]}"
        region_cache.db.regions.replace_one({"_id": rid}, {"_id": rid, "step": "init"}, upsert=True)

        class Resp:
            status_code = 429
            def json(self): return {}
            def raise_for_status(self): raise requests.HTTPError("429")

        seen_steps = []

        orig_update = region_cache._update

        def spy_update(r, **f):
            if "step" in f:
                seen_steps.append(f["step"])
            orig_update(r, **f)

        monkeypatch.setattr(region_cache, "_update", spy_update)
        monkeypatch.setattr(region_cache.time, "sleep", lambda s: None)
        import requests as _rq
        monkeypatch.setattr(_rq, "get", lambda *a, **k: Resp())

        with pytest.raises(RuntimeError):
            region_cache._fetch_elev_batch(rid, [(1, 2)])

        assert any("server busy" in s.lower() for s in seen_steps), f"steps={seen_steps}"
        region_cache.db.regions.delete_one({"_id": rid})

    def test_all_429_raises_friendly_resume_message(self, monkeypatch):
        rid = f"TEST_elev_{uuid.uuid4().hex[:8]}"
        region_cache.db.regions.replace_one({"_id": rid}, {"_id": rid}, upsert=True)

        class Resp:
            status_code = 429
            def json(self): return {}
            def raise_for_status(self): raise requests.HTTPError("429")

        monkeypatch.setattr(region_cache.time, "sleep", lambda s: None)
        import requests as _rq
        monkeypatch.setattr(_rq, "get", lambda *a, **k: Resp())

        with pytest.raises(RuntimeError) as exc:
            region_cache._fetch_elev_batch(rid, [(1, 2)])
        msg = str(exc.value)
        assert "Resume" in msg
        # Must NOT contain the raw open-meteo URL (friendly message)
        assert "api.open-meteo.com" not in msg
        region_cache.db.regions.delete_one({"_id": rid})

    def test_pause_during_429_wait_raises_stop_preload(self, monkeypatch):
        rid = f"TEST_elev_{uuid.uuid4().hex[:8]}"
        region_cache.db.regions.replace_one({"_id": rid}, {"_id": rid, "control": "pause"}, upsert=True)

        class Resp:
            status_code = 429
            def json(self): return {}
            def raise_for_status(self): raise requests.HTTPError("429")

        monkeypatch.setattr(region_cache.time, "sleep", lambda s: None)
        import requests as _rq
        monkeypatch.setattr(_rq, "get", lambda *a, **k: Resp())

        with pytest.raises(region_cache.StopPreload) as exc:
            region_cache._fetch_elev_batch(rid, [(1, 2)])
        assert exc.value.action == "pause"
        region_cache.db.regions.delete_one({"_id": rid})


# ------------------------------- FIX 2 -------------------------------
class TestOverpassRemarkRejection:
    def test_remark_200_raises_and_not_cached(self, monkeypatch):
        q = f"TEST_overpass_remark_{uuid.uuid4().hex}"
        key = hashlib.sha256(("v2:" + q).encode()).hexdigest()

        class Resp:
            status_code = 200
            def json(self):
                return {"remark": 'runtime error: Query timed out in "query"', "elements": []}

        monkeypatch.setattr(overpass_client.requests, "post", lambda *a, **k: Resp())
        monkeypatch.setattr(overpass_client.time, "sleep", lambda s: None)

        # make sure not already cached
        overpass_client.cache_col.delete_one({"_id": key})

        with pytest.raises(RuntimeError) as exc:
            overpass_client.overpass_query(q, use_cache=False)
        msg = str(exc.value).lower()
        assert "overload" in msg or "remark" in msg or "timed out" in msg or "unavailable" in msg

        assert overpass_client.cache_col.find_one({"_id": key}) is None

    def test_normal_200_is_cached(self, monkeypatch):
        q = f"TEST_overpass_ok_{uuid.uuid4().hex}"
        key = hashlib.sha256(("v2:" + q).encode()).hexdigest()
        overpass_client.cache_col.delete_one({"_id": key})

        class Resp:
            status_code = 200
            def json(self):
                return {"elements": [{"type": "node", "id": 1, "lat": 1.0, "lon": 2.0}]}

        monkeypatch.setattr(overpass_client.requests, "post", lambda *a, **k: Resp())
        data = overpass_client.overpass_query(q, use_cache=True)
        assert data["elements"][0]["id"] == 1

        hit = overpass_client.cache_col.find_one({"_id": key})
        assert hit is not None
        cached = json.loads(hit["response"])
        assert cached["elements"][0]["id"] == 1
        overpass_client.cache_col.delete_one({"_id": key})

    def test_v2_cache_key_prefix(self):
        q = "node_test_query_xyz"
        expected = hashlib.sha256(("v2:" + q).encode()).hexdigest()
        legacy = hashlib.sha256(q.encode()).hexdigest()
        assert expected != legacy  # proves v2 key differs from pre-fix key


# ------------------------------- FIX 3 -------------------------------
class TestZeroRoadsGuard:
    def test_zero_roads_marks_error_and_resets_ckpt(self, monkeypatch):
        rid = f"TEST_zero_{uuid.uuid4().hex[:8]}"
        doc = region_cache.make_region_doc(rid, "TEST zero", 55.34, -131.65, 0.5)
        region_cache.db.regions.replace_one({"_id": rid}, doc, upsert=True)

        monkeypatch.setattr(region_cache, "_fetch_tile", lambda *a, **k: [])
        monkeypatch.setattr(region_cache, "_fetch_elev_batch", lambda *a, **k: [])
        monkeypatch.setattr(region_cache, "_sample_elevation_points", lambda *a, **k: [])
        monkeypatch.setattr(region_cache.time, "sleep", lambda s: None)

        region_cache.run_preload(rid)

        r = region_cache.db.regions.find_one({"_id": rid})
        assert r["status"] == "error", r
        assert r.get("ckpt") is None
        err = (r.get("error") or "").lower()
        assert "resume" in err or "retry" in err

        region_cache.delete_region(rid)


# ------------------------------- Regressions -------------------------------
class TestRegressions:
    def test_list_regions(self):
        r = requests.get(f"{API}/regions", timeout=20)
        assert r.status_code == 200
        regions = r.json()
        assert isinstance(regions, list)
        self.regions_cache = regions

    def test_ketchikan_ready(self):
        r = requests.get(f"{API}/regions", timeout=20).json()
        ketch = [x for x in r if "Ketchikan" in x.get("name", "")]
        assert ketch, "Ketchikan region missing"
        k = ketch[0]
        assert k["status"] == "ready", k
        assert k["counts"].get("roads", 0) >= 400, k["counts"]

    def test_demo_route_pages(self):
        r = requests.post(f"{API}/pages", json={"route_id": "demo-route-tongass"}, timeout=60)
        assert r.status_code == 200, r.text
        data = r.json()
        pages = data.get("pages") or data
        if isinstance(pages, dict) and "pages" in pages:
            pages = pages["pages"]
        assert len(pages) == 2, data

    def test_export_ready_region(self):
        r = requests.get(f"{API}/regions", timeout=20).json()
        ready = [x for x in r if x.get("status") == "ready"]
        assert ready, "No ready regions"
        rid = ready[0]["id"]
        exp = requests.get(f"{API}/regions/{rid}/export", timeout=60)
        assert exp.status_code == 200
        payload = exp.json()
        assert payload.get("format") == "gmc-region-pack"
        assert "region" in payload and "chunks" in payload
