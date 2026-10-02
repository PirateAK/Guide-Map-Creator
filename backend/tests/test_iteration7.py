"""Iteration 7 - Area Map feature tests."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://route-diagram-pdf.preview.emergentagent.com").rstrip("/")
# Use localhost for potentially slow calls
LOCAL = "http://localhost:8001"

AREA_INPUT = {"region": "Ketchikan, Alaska", "mode": "downtown", "query": "Creek Street", "radius_ft": 1320}


@pytest.fixture(scope="module")
def area_id():
    r = requests.post(f"{LOCAL}/api/areas/build", json=AREA_INPUT, timeout=180)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "area_id" in data
    return data["area_id"], data


# ----- Area build/get/locate -----
class TestAreaBuild:
    def test_build_downtown(self, area_id):
        aid, data = area_id
        assert isinstance(data.get("roads"), list) and len(data["roads"]) > 100
        assert isinstance(data.get("pois"), list)
        assert "labels" in data
        assert "aspect" in data and "width_ft" in data

    def test_get_area(self, area_id):
        aid, _ = area_id
        r = requests.get(f"{BASE_URL}/api/areas/{aid}", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert len(d["roads"]) > 100

    def test_get_area_404(self):
        r = requests.get(f"{BASE_URL}/api/areas/does-not-exist-xyz", timeout=20)
        assert r.status_code == 404

    def test_locate(self, area_id):
        aid, _ = area_id
        r = requests.post(f"{BASE_URL}/api/areas/{aid}/locate",
                          json={"query": "Totem Heritage Center, Ketchikan"}, timeout=60)
        assert r.status_code == 200
        d = r.json()
        assert "x" in d and "y" in d and "inside" in d


# ----- Area PDF export -----
class TestAreaPDF:
    def test_area_pdf(self, area_id):
        aid, _ = area_id
        payload = {
            "area_id": aid,
            "settings": {},
            "markers": [{"x": 0.5, "y": 0.4, "label": "X", "icon": "shop", "note": "hours"}],
        }
        r = requests.post(f"{LOCAL}/api/export/area-pdf", json=payload, timeout=120)
        assert r.status_code == 200
        assert len(r.content) > 30_000
        assert r.content[:4] == b"%PDF"


# ----- Strip export with attached area, batch, share flows -----
DEMO = {"region": "Ketchikan, Alaska", "road_name": "Tongass Highway", "start_landmark": "Ketchikan Creek"}


@pytest.fixture(scope="module")
def route_id():
    r = requests.post(f"{LOCAL}/api/routes/build", json=DEMO, timeout=180)
    assert r.status_code == 200, r.text
    return r.json()["route_id"]


class TestStripWithAreaAttach:
    def test_strip_pdf_with_attached_area(self, route_id, area_id):
        aid, _ = area_id
        payload = {"route_id": route_id, "settings": {"attached_area_ids": [aid]}}
        r = requests.post(f"{LOCAL}/api/export/pdf", json=payload, timeout=180)
        assert r.status_code == 200
        assert r.content[:4] == b"%PDF"
        # should have more pages than base - a simple heuristic: size > base
        assert len(r.content) > 50_000


class TestAreaProjectShareAndBatch:
    @classmethod
    def setup_class(cls):
        cls.created_pid = None
        cls.share_token = None

    def test_01_create_area_project(self, area_id):
        aid, _ = area_id
        payload = {
            "name": "TEST_area_share_proj",
            "type": "area",
            "area_id": aid,
            "settings": {},
            "markers": [{"x": 0.4, "y": 0.5, "label": "S", "icon": "star", "note": "n"}],
        }
        r = requests.post(f"{BASE_URL}/api/projects", json=payload, timeout=30)
        assert r.status_code in (200, 201), r.text
        d = r.json()
        TestAreaProjectShareAndBatch.created_pid = d.get("id") or d.get("project_id") or d.get("_id")
        assert TestAreaProjectShareAndBatch.created_pid

    def test_02_list_projects_has_type(self):
        r = requests.get(f"{BASE_URL}/api/projects", timeout=30)
        assert r.status_code == 200
        arr = r.json()
        assert any("type" in p for p in arr)
        mine = [p for p in arr if p.get("name") == "TEST_area_share_proj"]
        assert mine and mine[0].get("type") == "area"

    def test_03_batch_with_area_project(self):
        pid = TestAreaProjectShareAndBatch.created_pid
        r = requests.post(f"{LOCAL}/api/export/batch", json={"project_ids": [pid]}, timeout=180)
        assert r.status_code == 200
        assert r.content[:4] == b"%PDF"

    def test_04_share_create(self):
        pid = TestAreaProjectShareAndBatch.created_pid
        r = requests.post(f"{BASE_URL}/api/projects/{pid}/share", timeout=30)
        assert r.status_code == 200
        tok = r.json().get("token") or r.json().get("share_token")
        assert tok
        TestAreaProjectShareAndBatch.share_token = tok

    def test_05_share_get(self):
        tok = TestAreaProjectShareAndBatch.share_token
        r = requests.get(f"{BASE_URL}/api/share/{tok}", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d.get("type") == "area"
        assert "area" in d or "area_id" in d
        assert "markers" in d

    def test_06_share_pdf(self):
        tok = TestAreaProjectShareAndBatch.share_token
        r = requests.get(f"{LOCAL}/api/share/{tok}/pdf", timeout=180)
        assert r.status_code == 200
        assert r.content[:4] == b"%PDF"

    def test_07_delete_share_and_project(self):
        tok = TestAreaProjectShareAndBatch.share_token
        pid = TestAreaProjectShareAndBatch.created_pid
        # Revoke share
        r = requests.delete(f"{BASE_URL}/api/projects/{pid}/share", timeout=30)
        assert r.status_code in (200, 204)
        # Delete project
        r = requests.delete(f"{BASE_URL}/api/projects/{pid}", timeout=30)
        assert r.status_code in (200, 204)
