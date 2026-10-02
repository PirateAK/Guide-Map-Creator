"""Backend tests for iteration-3 features: theme presets, elevation profile, marker notes/footnotes, batch export."""
import io
import os

import pytest
import requests
from pypdf import PdfReader

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="module")
def demo_route(session):
    r = session.post(f"{API}/routes/build", json={
        "region": "Ketchikan, Alaska",
        "road_name": "Tongass Highway",
        "start_landmark": "Ketchikan Creek",
    }, timeout=120)
    assert r.status_code == 200, r.text[:300]
    return r.json()


def _pdf_pages(content):
    return len(PdfReader(io.BytesIO(content)).pages)


# ---- Elevation + Footnotes on /pages ----
class TestPagesElevationFootnotes:
    def test_elevation_present_and_footnotes(self, session, demo_route):
        r = session.post(f"{API}/pages", json={
            "route_id": demo_route["route_id"],
            "settings": {"max_pages": 2, "orientation": "landscape", "page_size": "letter",
                         "toggles": {"major_only": True}},
            "markers": [
                {"id": "m1", "mile": 3.2, "label": "Salmon Lodge", "icon": "lodging",
                 "mode": "online", "side": "above", "offset_miles": 0.0, "note": "Cash only"}
            ],
        }, timeout=30)
        assert r.status_code == 200, r.text[:300]
        data = r.json()
        assert len(data["pages"]) == 2
        found_elev = False
        found_footnote = False
        for p in data["pages"]:
            # Elevation key must exist
            assert "elevation" in p
            if p["elevation"]:
                found_elev = True
                e = p["elevation"]
                assert "points" in e and len(e["points"]) >= 2
                assert "min_ft" in e and "max_ft" in e
                assert e["min_ft"] <= e["max_ft"]
                for pt in e["points"]:
                    assert "t" in pt and "ft" in pt
                    assert 0.0 <= pt["t"] <= 1.0
            # Footnotes
            assert "footnotes" in p
            for fn in p["footnotes"]:
                found_footnote = True
                assert fn["num"] >= 1
                assert fn["note"] == "Cash only"
                # Marker label should have superscript suffix on its item label
                marker_items = [i for i in p["items"] if i["kind"] == "marker"]
                # at least one marker label contains the base label (with superscript appended)
                assert any("Salmon Lodge" in m["label"] for m in marker_items)
                # ensure some superscript digit character present
                assert any(any(ch in m["label"] for ch in "\u00b9\u00b2\u00b3\u2070\u2074\u2075\u2076\u2077\u2078\u2079")
                           for m in marker_items)
        assert found_elev, "No page had elevation data"
        assert found_footnote, "No page had footnotes"

    def test_elevation_disabled(self, session, demo_route):
        r = session.post(f"{API}/pages", json={
            "route_id": demo_route["route_id"],
            "settings": {"max_pages": 2, "toggles": {"elevation": False, "major_only": True}},
            "markers": [],
        }, timeout=30)
        assert r.status_code == 200
        data = r.json()
        for p in data["pages"]:
            assert p["elevation"] is None


# ---- Theme-based PDF exports ----
class TestThemePdf:
    @pytest.mark.parametrize("theme", ["high_contrast", "muted"])
    def test_pdf_theme(self, session, demo_route, theme):
        r = session.post(f"{API}/export/pdf", json={
            "route_id": demo_route["route_id"],
            "settings": {"orientation": "landscape", "page_size": "letter",
                         "max_pages": 2, "include_cover": True, "theme": theme,
                         "toggles": {"major_only": True}},
            "markers": [
                {"id": "m1", "mile": 3.2, "label": "Salmon Lodge", "icon": "lodging",
                 "mode": "online", "side": "above", "offset_miles": 0.0, "note": "Cash only"}
            ],
        }, timeout=60)
        assert r.status_code == 200, r.text[:300]
        assert r.content.startswith(b"%PDF")
        n = _pdf_pages(r.content)
        assert n == 3, f"Theme {theme}: expected 3 pages, got {n}"


# ---- Batch export ----
class TestBatchExport:
    def test_batch_export_two_projects(self, session, demo_route):
        created_ids = []
        try:
            for i, name in enumerate(["TEST_batch_a", "TEST_batch_b"]):
                r = session.post(f"{API}/projects", json={
                    "name": name,
                    "route_id": demo_route["route_id"],
                    "params": {"region": "Ketchikan, Alaska", "road_name": "Tongass Highway"},
                    "settings": {"orientation": "landscape", "page_size": "letter",
                                 "max_pages": 2, "include_cover": True,
                                 "theme": "classic" if i == 0 else "muted",
                                 "toggles": {"major_only": True}},
                    "markers": [],
                }, timeout=20)
                assert r.status_code == 200, r.text[:300]
                created_ids.append(r.json()["id"])

            r = session.post(f"{API}/export/batch", json={
                "project_ids": created_ids, "title": "Test Book"
            }, timeout=90)
            assert r.status_code == 200, r.text[:300]
            assert r.content.startswith(b"%PDF")
            n = _pdf_pages(r.content)
            # 1 (book cover) + 2 projects * (1 cover + 2 map pages) = 1 + 6 = 7
            assert n == 7, f"Expected 7 pages (1 book cover + 2 * (cover+2 maps)), got {n}"
        finally:
            for pid in created_ids:
                session.delete(f"{API}/projects/{pid}", timeout=10)

    def test_batch_export_unknown_ids(self, session):
        r = session.post(f"{API}/export/batch", json={
            "project_ids": ["no-such-id-1", "no-such-id-2"],
            "title": "Nope",
        }, timeout=15)
        assert r.status_code == 404
        assert "detail" in r.json()
