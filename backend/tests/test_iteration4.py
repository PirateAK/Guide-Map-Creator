"""Backend tests for iteration 4: share links + export/import projects."""
import os
import json
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    # fallback: read frontend .env
    with open("/app/frontend/.env") as f:
        for line in f:
            if line.startswith("REACT_APP_BACKEND_URL="):
                BASE_URL = line.split("=", 1)[1].strip().rstrip("/")

API = f"{BASE_URL}/api"
DEMO = {"region": "Ketchikan, Alaska", "road_name": "Tongass Highway", "start_landmark": "Ketchikan Creek"}


@pytest.fixture(scope="module")
def route_id():
    r = requests.post(f"{API}/routes/build", json=DEMO, timeout=120)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "route_id" in data, data
    return data["route_id"]


@pytest.fixture(scope="module")
def project(route_id):
    payload = {"name": "TEST_share_proj", "route_id": route_id, "params": DEMO, "markers": []}
    r = requests.post(f"{API}/projects", json=payload, timeout=30)
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    yield r.json()
    requests.delete(f"{API}/projects/{pid}")


# ---------- Share link tests ----------
class TestShare:
    def test_share_returns_token(self, project):
        r = requests.post(f"{API}/projects/{project['id']}/share", timeout=15)
        assert r.status_code == 200, r.text
        tok = r.json().get("token")
        assert isinstance(tok, str) and len(tok) >= 8
        project["_tok"] = tok

    def test_share_idempotent(self, project):
        tok1 = project["_tok"]
        r = requests.post(f"{API}/projects/{project['id']}/share", timeout=15)
        assert r.status_code == 200
        assert r.json()["token"] == tok1

    def test_get_shared_ok(self, project):
        tok = project["_tok"]
        r = requests.get(f"{API}/share/{tok}", timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        for k in ("name", "road_name", "settings", "pages"):
            assert k in data, f"missing {k}"
        assert isinstance(data["pages"], list) and len(data["pages"]) > 0

    def test_get_shared_bad_token(self):
        r = requests.get(f"{API}/share/badtoken_zzz", timeout=15)
        assert r.status_code == 404


# ---------- Export / Import tests ----------
class TestExportImport:
    def test_export_projects_json(self, project):
        r = requests.get(f"{API}/projects/export", timeout=30)
        assert r.status_code == 200
        assert "attachment" in r.headers.get("Content-Disposition", "")
        data = r.json()
        assert data.get("version") == 1
        assert isinstance(data["projects"], list)
        assert isinstance(data["routes"], dict)
        # our project should be present with share_token
        ours = [p for p in data["projects"] if p["id"] == project["id"]]
        assert len(ours) == 1
        assert ours[0].get("share_token")  # share_token present
        pytest.exported_payload = data

    def test_delete_then_import_restores(self, project):
        pid = project["id"]
        tok = project["_tok"]
        payload = pytest.exported_payload
        # delete
        requests.delete(f"{API}/projects/{pid}")
        # verify gone from list
        lst = requests.get(f"{API}/projects").json()
        assert not any(p["id"] == pid for p in lst)
        # import
        r = requests.post(f"{API}/projects/import", json=payload, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["imported"] >= 1
        # share token still resolves
        s = requests.get(f"{API}/share/{tok}", timeout=30)
        assert s.status_code == 200

    def test_import_garbage_422(self):
        r = requests.post(f"{API}/projects/import", json={"projects": [], "routes": {}}, timeout=15)
        assert r.status_code == 422
