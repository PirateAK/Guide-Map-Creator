"""Backend tests for iteration 6 features:
- grade_threshold on /api/pages and PDF
- Project duplicate endpoint
- Places notes field (opening_hours/phone)
- PDF with marker note
Regression: already covered by test_iteration5.
"""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    with open("/app/frontend/.env") as f:
        for line in f:
            if line.startswith("REACT_APP_BACKEND_URL="):
                BASE_URL = line.split("=", 1)[1].strip().rstrip("/")
API = f"{BASE_URL}/api"

DEMO = {"region": "Ketchikan, Alaska", "road_name": "Tongass Highway",
        "start_landmark": "Ketchikan Creek"}


@pytest.fixture(scope="module")
def route():
    r = requests.post(f"{API}/routes/build", json=DEMO, timeout=120)
    assert r.status_code == 200, r.text
    return r.json()


# ---------- Grade threshold ----------
def _steep_count(route_id, threshold):
    payload = {"route_id": route_id,
               "settings": {"grade_threshold": threshold,
                            "toggles": {"elevation": True}},
               "markers": []}
    r = requests.post(f"{API}/pages", json=payload, timeout=60)
    assert r.status_code == 200, r.text
    total = 0
    for pg in r.json()["pages"]:
        ev = pg.get("elevation") or {}
        total += len(ev.get("steep") or [])
    return total


class TestGradeThreshold:
    def test_lower_threshold_has_more_or_equal_steep(self, route):
        rid = route["route_id"]
        c5 = _steep_count(rid, 5)
        c10 = _steep_count(rid, 10)
        print(f"steep@5={c5}  steep@10={c10}")
        assert c5 >= 1, "Demo route should have steep callouts at 5%"
        assert c10 <= c5, f"grade 10 ({c10}) should be <= grade 5 ({c5})"

    def test_invalid_threshold_falls_back(self, route):
        rid = route["route_id"]
        payload = {"route_id": rid,
                   "settings": {"grade_threshold": "garbage",
                                "toggles": {"elevation": True}},
                   "markers": []}
        r = requests.post(f"{API}/pages", json=payload, timeout=60)
        # Either Pydantic rejects or backend falls back to 5
        if r.status_code == 200:
            total = sum(len((p.get("elevation") or {}).get("steep") or [])
                        for p in r.json()["pages"])
            c5 = _steep_count(rid, 5)
            assert total == c5
        else:
            assert r.status_code in (400, 422)

    def test_missing_threshold_defaults_to_5(self, route):
        rid = route["route_id"]
        payload = {"route_id": rid,
                   "settings": {"toggles": {"elevation": True}},
                   "markers": []}
        r = requests.post(f"{API}/pages", json=payload, timeout=60)
        assert r.status_code == 200
        total = sum(len((p.get("elevation") or {}).get("steep") or [])
                    for p in r.json()["pages"])
        assert total == _steep_count(rid, 5)


# ---------- Project duplicate ----------
class TestDuplicate:
    def test_duplicate_flow(self, route):
        # Create a project
        payload = {"name": "TEST_dup_src", "route_id": route["route_id"],
                   "params": {}, "settings": {"grade_threshold": 7},
                   "markers": [{"mile": 0.5, "label": "X", "icon": "star", "note": "hello"}]}
        r = requests.post(f"{API}/projects", json=payload, timeout=30)
        assert r.status_code == 200, r.text
        pid = r.json()["id"]
        created = [pid]

        try:
            # Duplicate
            r2 = requests.post(f"{API}/projects/{pid}/duplicate", timeout=30)
            assert r2.status_code == 200, r2.text
            body = r2.json()
            assert "id" in body and "name" in body
            assert body["name"] == "TEST_dup_src (copy)"
            new_id = body["id"]
            created.append(new_id)
            assert new_id != pid

            # Verify via GET /projects
            r3 = requests.get(f"{API}/projects", timeout=30)
            assert r3.status_code == 200
            projs = {p["id"]: p for p in r3.json()}
            assert new_id in projs
            copy = projs[new_id]
            orig = projs[pid]
            assert copy["name"] == "TEST_dup_src (copy)"
            assert copy["route_id"] == orig["route_id"]
            assert copy["settings"] == orig["settings"]
            assert copy["markers"] == orig["markers"]
            assert not copy.get("share_token")
        finally:
            for i in created:
                requests.delete(f"{API}/projects/{i}", timeout=10)

    def test_duplicate_404(self):
        r = requests.post(f"{API}/projects/nonexistent-xyz/duplicate", timeout=15)
        assert r.status_code == 404


# ---------- Place notes ----------
class TestPlaceNotes:
    def test_essentials_has_notes(self, route):
        rid = route["route_id"]
        r = requests.post(f"{API}/routes/{rid}/places",
                          json={"group": "essentials", "radius_ft": 500}, timeout=120)
        assert r.status_code == 200
        places = r.json()["places"]
        # Every place has 'note' key
        assert all("note" in p for p in places)
        with_notes = [p for p in places if (p.get("note") or "").strip()]
        print(f"{len(with_notes)}/{len(places)} places have notes")
        assert len(with_notes) >= 1, "Expected at least one essentials place with note"


# ---------- PDF with threshold + marker notes ----------
class TestPdfExport:
    def test_pdf_with_grade_threshold(self, route):
        payload = {"route_id": route["route_id"], "markers": [],
                   "settings": {"grade_threshold": 10,
                                "toggles": {"elevation": True}}}
        r = requests.post(f"{API}/export/pdf", json=payload, timeout=120)
        assert r.status_code == 200
        assert r.content[:4] == b"%PDF"
        assert len(r.content) > 20_000

    def test_pdf_with_marker_note(self, route):
        payload = {"route_id": route["route_id"],
                   "markers": [{"mile": 0.5, "label": "Pioneer Cafe",
                                "icon": "food", "side": "above",
                                "note": "Mon-Sat 06:00-14:00 \u00b7 907-225-3337"}],
                   "settings": {}}
        r = requests.post(f"{API}/export/pdf", json=payload, timeout=120)
        assert r.status_code == 200
        assert r.content[:4] == b"%PDF"
        assert len(r.content) > 20_000
