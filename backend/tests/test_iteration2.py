"""Backend tests for iteration-2 features: cover page, large page sizes, chain_index, candidates."""
import io
import os

import pytest
import requests
from pypdf import PdfReader

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
# Direct localhost bypass for long-running Overpass calls (ingress has 100s timeout)
LOCAL = "http://localhost:8001/api"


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


def _pdf_info(content):
    reader = PdfReader(io.BytesIO(content))
    pages = reader.pages
    sizes = [(float(p.mediabox.width), float(p.mediabox.height)) for p in pages]
    return len(pages), sizes


# ---- Cover page toggle ----
class TestCoverPage:
    def test_pdf_with_cover(self, session, demo_route):
        r = session.post(f"{API}/export/pdf", json={
            "route_id": demo_route["route_id"],
            "settings": {"orientation": "landscape", "page_size": "letter",
                         "max_pages": 2, "include_cover": True,
                         "toggles": {"major_only": True}},
            "markers": [],
        }, timeout=60)
        assert r.status_code == 200
        assert r.content.startswith(b"%PDF")
        n, _ = _pdf_info(r.content)
        assert n == 3, f"Expected cover+2 pages=3, got {n}"

    def test_pdf_without_cover(self, session, demo_route):
        r = session.post(f"{API}/export/pdf", json={
            "route_id": demo_route["route_id"],
            "settings": {"orientation": "landscape", "page_size": "letter",
                         "max_pages": 2, "include_cover": False,
                         "toggles": {"major_only": True}},
            "markers": [],
        }, timeout=60)
        assert r.status_code == 200
        n, _ = _pdf_info(r.content)
        assert n == 2, f"Expected only 2 map pages, got {n}"


# ---- Large page sizes (tabloid, archd) ----
class TestLargeSizes:
    @pytest.mark.parametrize("page_size,expected_w_pt,expected_h_pt", [
        ("tabloid", 17 * 72, 11 * 72),   # 1224 x 792 landscape
        ("archd", 36 * 72, 24 * 72),     # 2592 x 1728 landscape
    ])
    def test_landscape_dimensions(self, session, demo_route, page_size, expected_w_pt, expected_h_pt):
        r = session.post(f"{API}/export/pdf", json={
            "route_id": demo_route["route_id"],
            "settings": {"orientation": "landscape", "page_size": page_size,
                         "max_pages": 2, "include_cover": False,
                         "toggles": {"major_only": True}},
            "markers": [],
        }, timeout=120)
        assert r.status_code == 200, r.text[:300]
        assert r.content.startswith(b"%PDF")
        n, sizes = _pdf_info(r.content)
        assert n == 2
        # Matplotlib may emit at any DPI but PDF uses points (72pt=1in).
        for w, h in sizes:
            assert abs(w - expected_w_pt) < 2, f"width {w}, expected {expected_w_pt} for {page_size}"
            assert abs(h - expected_h_pt) < 2, f"height {h}, expected {expected_h_pt} for {page_size}"


# ---- chain_index parameter ----
class TestChainIndex:
    def test_demo_with_chain_index_0(self, session):
        """Passing chain_index for an unambiguous road should still return a normal route."""
        r = session.post(f"{API}/routes/build", json={
            "region": "Ketchikan, Alaska",
            "road_name": "Tongass Highway",
            "start_landmark": "Ketchikan Creek",
            "chain_index": 0,
        }, timeout=120)
        assert r.status_code == 200, r.text[:300]
        data = r.json()
        assert "candidates" not in data
        assert "route_id" in data
        assert data["total_miles"] > 1


# ---- Candidate response shape (best-effort, upstream may 502) ----
class TestCandidates:
    def test_ambiguous_road_candidates(self):
        """Try a road likely to have multiple disconnected chains. Overpass may time out."""
        payload = {"region": "Boise, Idaho", "road_name": "Main Street"}
        try:
            r = requests.post(f"{LOCAL}/routes/build", json=payload, timeout=150)
        except requests.exceptions.RequestException as e:
            pytest.skip(f"Upstream Overpass unreachable: {e}")

        if r.status_code in (502, 504):
            pytest.skip(f"Overpass upstream {r.status_code} — environmental")
        assert r.status_code == 200, r.text[:300]
        data = r.json()
        if "candidates" not in data:
            # Road resolved to a single chain; still valid behaviour.
            pytest.skip("No ambiguity for this road at test time")

        cands = data["candidates"]
        assert isinstance(cands, list) and len(cands) >= 2
        c0 = cands[0]
        for k in ("index", "names", "length_miles", "center"):
            assert k in c0, f"candidate missing key {k}: {c0}"
        assert "lat" in c0["center"] and "lon" in c0["center"]
        assert isinstance(c0["index"], int)
        assert isinstance(c0["length_miles"], (int, float))

        # Rebuild with chain_index -> should return a normal route
        chosen = cands[0]["index"]
        try:
            r2 = requests.post(f"{LOCAL}/routes/build",
                               json={**payload, "chain_index": chosen},
                               timeout=150)
        except requests.exceptions.RequestException as e:
            pytest.skip(f"Second build unreachable: {e}")
        if r2.status_code in (502, 504):
            pytest.skip(f"Overpass upstream {r2.status_code} on rebuild")
        assert r2.status_code == 200, r2.text[:300]
        d2 = r2.json()
        assert "candidates" not in d2
        assert "route_id" in d2
