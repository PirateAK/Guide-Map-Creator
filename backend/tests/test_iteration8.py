"""Iteration 8 tests: demo seed, custom theming, zoom boxes, region pause/resume/cancel,
region pack export/import, offline area build, regressions."""
import os
import time
import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"

DEMO_ROUTE = "demo-route-tongass"


@pytest.fixture(scope="module")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# ---------- Demo Seed Pack ----------
class TestDemoSeed:
    def test_seed_returns_two_projects(self, session):
        r = session.post(f"{API}/demo/seed")
        assert r.status_code == 200
        assert r.json()["projects"] == 2

    def test_seed_idempotent(self, session):
        r1 = session.post(f"{API}/demo/seed")
        r2 = session.post(f"{API}/demo/seed")
        assert r1.json()["projects"] == 2
        assert r2.json()["projects"] == 2
        # Confirm demo projects visible in list and only 2 "Demo —" entries
        proj = session.get(f"{API}/projects").json()
        demos = [p for p in proj if p["name"].startswith("Demo \u2014") or p["name"].startswith("Demo —")]
        assert len(demos) == 2, f"Expected exactly 2 demo projects, got {len(demos)}: {[p['name'] for p in demos]}"

    def test_demo_route_renders_pages(self, session):
        r = session.post(f"{API}/pages", json={"route_id": DEMO_ROUTE,
                                               "settings": {"max_pages": 2},
                                               "markers": []})
        assert r.status_code == 200, r.text
        data = r.json()
        assert len(data["pages"]) >= 1
        assert data["road_name"]


# ---------- Custom Theming ----------
class TestCustomTheme:
    def test_pages_with_custom_theme_and_font(self, session):
        payload = {"route_id": DEMO_ROUTE,
                   "settings": {"theme": "custom",
                                "custom_theme": {"line": "#1B4332"},
                                "font": "serif", "max_pages": 1},
                   "markers": []}
        r = session.post(f"{API}/pages", json=payload)
        assert r.status_code == 200, r.text
        assert "pages" in r.json()

    def test_export_pdf_with_custom_theme(self, session):
        payload = {"route_id": DEMO_ROUTE,
                   "settings": {"theme": "custom",
                                "custom_theme": {"line": "#1B4332"},
                                "font": "serif", "max_pages": 1},
                   "markers": []}
        r = session.post(f"{API}/export/pdf", json=payload)
        assert r.status_code == 200, r.text
        assert r.content[:4] == b"%PDF"
        assert len(r.content) > 1000


# ---------- Zoom Boxes ----------
class TestZoomBoxes:
    def test_pages_with_zoom_box(self, session):
        payload = {"route_id": DEMO_ROUTE,
                   "settings": {"max_pages": 1,
                                "zoom_boxes": [{"id": "z1", "start_mile": 0,
                                                "end_mile": 1.5, "label": "Test"}]},
                   "markers": []}
        r = session.post(f"{API}/pages", json=payload)
        assert r.status_code == 200, r.text
        pages = r.json()["pages"]
        assert len(pages) >= 1
        zooms = pages[0].get("zooms", [])
        assert len(zooms) >= 1, f"Expected zooms in page[0], got: {pages[0].keys()}"
        z = zooms[0]
        assert "t0" in z and "t1" in z
        assert "items" in z

    def test_pdf_with_zoom_box(self, session):
        payload = {"route_id": DEMO_ROUTE,
                   "settings": {"max_pages": 1,
                                "zoom_boxes": [{"id": "z1", "start_mile": 0,
                                                "end_mile": 1.5, "label": "Test"}]},
                   "markers": []}
        r = session.post(f"{API}/export/pdf", json=payload)
        assert r.status_code == 200
        assert r.content[:4] == b"%PDF"


# ---------- Region Pause/Resume/Cancel + Export/Import ----------
class TestRegionLifecycle:
    def test_404_unknown(self, session):
        for ep in ["pause", "resume", "cancel"]:
            r = session.post(f"{API}/regions/does-not-exist/{ep}")
            assert r.status_code == 404

    def test_export_import_roundtrip(self, session):
        regions = session.get(f"{API}/regions").json()
        ready = [r for r in regions if r["status"] == "ready"]
        assert ready, "Need at least one ready region"
        rid = ready[0]["id"]
        orig_counts = ready[0]["counts"]
        orig_name = ready[0]["name"]

        # Export
        exp = session.get(f"{API}/regions/{rid}/export")
        assert exp.status_code == 200
        pack = exp.json()
        assert pack["format"] == "gmc-region-pack"
        assert "region" in pack and "chunks" in pack
        assert len(pack["chunks"]) > 0

        # Delete original
        d = session.delete(f"{API}/regions/{rid}")
        assert d.status_code == 200

        # Import
        imp = session.post(f"{API}/regions/import", json=pack)
        assert imp.status_code == 200, imp.text
        body = imp.json()
        assert "id" in body and "name" in body
        new_rid = body["id"]

        # Verify status ready and counts intact
        regions2 = session.get(f"{API}/regions").json()
        new_region = next((r for r in regions2 if r["id"] == new_rid), None)
        assert new_region is not None
        assert new_region["status"] == "ready"
        assert new_region["counts"] == orig_counts, f"Counts mismatch: {new_region['counts']} vs {orig_counts}"
        assert new_region["name"] == orig_name

    def test_export_non_ready_422(self, session):
        regions = session.get(f"{API}/regions").json()
        non_ready = [r for r in regions if r["status"] != "ready"]
        if not non_ready:
            pytest.skip("No non-ready region to test 422 export")
        rid = non_ready[0]["id"]
        r = session.get(f"{API}/regions/{rid}/export")
        assert r.status_code == 422

    def test_pause_resume_endpoints_respond(self, session):
        regions = session.get(f"{API}/regions").json()
        # Use any region, including ready
        if not regions:
            pytest.skip("No regions")
        rid = regions[0]["id"]
        # Pause
        p = session.post(f"{API}/regions/{rid}/pause")
        assert p.status_code == 200
        assert p.json()["ok"] is True
        # Resume
        r = session.post(f"{API}/regions/{rid}/resume")
        assert r.status_code == 200
        assert r.json()["ok"] is True


# ---------- Offline area build (served from cache) ----------
class TestOfflineAreaBuild:
    def test_cached_area_build(self, session):
        payload = {"region": "Ketchikan, Alaska", "mode": "downtown",
                   "query": "Creek Street", "radius_ft": 1000,
                   "include_buildings": True}
        start = time.time()
        r = session.post(f"{API}/areas/build", json=payload, timeout=30)
        elapsed = time.time() - start
        assert r.status_code == 200, r.text
        assert elapsed < 25, f"Took too long: {elapsed}s (expected offline cache)"
        data = r.json()
        assert "area_id" in data
        assert "pois" in data or "roads" in data


# ---------- Regression ----------
class TestRegression:
    def test_pages_default_settings(self, session):
        r = session.post(f"{API}/pages", json={"route_id": DEMO_ROUTE,
                                               "settings": {}, "markers": []})
        assert r.status_code == 200
        pages = r.json()["pages"]
        assert len(pages) >= 1

    def test_pdf_default(self, session):
        r = session.post(f"{API}/export/pdf", json={"route_id": DEMO_ROUTE,
                                                     "settings": {}, "markers": []})
        assert r.status_code == 200
        assert r.content[:4] == b"%PDF"

    def test_projects_crud(self, session):
        c = session.post(f"{API}/projects", json={"name": "TEST_iter8_crud", "type": "strip",
                                                   "route_id": DEMO_ROUTE,
                                                   "settings": {}, "markers": []})
        assert c.status_code == 200
        pid = c.json()["id"]
        lst = session.get(f"{API}/projects").json()
        assert any(p["id"] == pid for p in lst)
        upd = session.put(f"{API}/projects/{pid}", json={"name": "TEST_iter8_crud2",
                                                          "type": "strip",
                                                          "route_id": DEMO_ROUTE,
                                                          "settings": {}, "markers": []})
        assert upd.status_code == 200
        d = session.delete(f"{API}/projects/{pid}")
        assert d.status_code == 200

    def test_share_flow(self, session):
        c = session.post(f"{API}/projects", json={"name": "TEST_iter8_share", "type": "strip",
                                                   "route_id": DEMO_ROUTE,
                                                   "settings": {}, "markers": []})
        pid = c.json()["id"]
        s = session.post(f"{API}/projects/{pid}/share")
        assert s.status_code == 200
        token = s.json()["token"]
        g = session.get(f"{API}/share/{token}")
        assert g.status_code == 200
        session.delete(f"{API}/projects/{pid}/share")
        session.delete(f"{API}/projects/{pid}")
