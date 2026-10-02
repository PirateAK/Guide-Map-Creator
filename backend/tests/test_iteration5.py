"""Backend tests for iteration 5-7 features: Places Along Route + True Road View."""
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
    d = r.json()
    return d  # has route_id, total_miles, zero_label etc.


# ---------- Places Along Route ----------
class TestPlaces:
    def test_essentials(self, route):
        rid = route["route_id"]
        r = requests.post(f"{API}/routes/{rid}/places",
                          json={"group": "essentials", "radius_ft": 500}, timeout=120)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["group"] == "essentials"
        assert body["radius_ft"] == 500
        places = body["places"]
        assert isinstance(places, list) and len(places) > 0
        total_miles = route["total_miles"]
        for p in places[:20]:
            for key in ("id", "name", "kind", "icon", "mile", "side", "offset_miles"):
                assert key in p, f"missing {key} in {p}"
            assert p["side"] in ("left", "right", "above", "below")
            assert isinstance(p["mile"], (int, float))
            assert -total_miles - 1 <= p["mile"] <= total_miles + 1

    @pytest.mark.parametrize("group", ["attractions", "services", "shopping"])
    def test_other_groups_200(self, route, group):
        rid = route["route_id"]
        r = requests.post(f"{API}/routes/{rid}/places",
                          json={"group": group, "radius_ft": 500}, timeout=120)
        # allow one retry for overpass 502
        if r.status_code == 502:
            r = requests.post(f"{API}/routes/{rid}/places",
                              json={"group": group, "radius_ft": 500}, timeout=120)
        assert r.status_code == 200, r.text
        assert isinstance(r.json()["places"], list)

    def test_invalid_group_422(self, route):
        rid = route["route_id"]
        r = requests.post(f"{API}/routes/{rid}/places",
                          json={"group": "garbage", "radius_ft": 500}, timeout=30)
        assert r.status_code == 422, r.text

    def test_bad_route_404(self):
        r = requests.post(f"{API}/routes/nonexistent-xyz/places",
                          json={"group": "essentials", "radius_ft": 500}, timeout=30)
        assert r.status_code == 404


# ---------- True Road View / pages ----------
class TestPagesTrueView:
    def test_true_mode_pages_have_path(self, route):
        rid = route["route_id"]
        payload = {"route_id": rid, "settings": {"view_mode": "true", "smoothing": 40},
                   "markers": []}
        r = requests.post(f"{API}/pages", json=payload, timeout=60)
        assert r.status_code == 200, r.text
        pages = r.json()["pages"]
        assert len(pages) > 0
        for pg in pages:
            assert "path" in pg
            assert isinstance(pg["path"], list)
            assert len(pg["path"]) >= 50  # ~120 points
            pt = pg["path"][0]
            for k in ("t", "x", "y"):
                assert k in pt

    def test_schematic_mode_path_null(self, route):
        rid = route["route_id"]
        payload = {"route_id": rid, "settings": {"view_mode": "schematic"}, "markers": []}
        r = requests.post(f"{API}/pages", json=payload, timeout=60)
        assert r.status_code == 200, r.text
        for pg in r.json()["pages"]:
            assert pg.get("path") is None


# ---------- PDF export in true mode ----------
class TestPdfTrueView:
    @pytest.mark.parametrize("orientation,size,smoothing",
                             [("landscape", "letter", 0),
                              ("landscape", "letter", 100),
                              ("portrait", "book", 40)])
    def test_pdf_true(self, route, orientation, size, smoothing):
        rid = route["route_id"]
        payload = {"route_id": rid, "markers": [],
                   "settings": {"view_mode": "true", "smoothing": smoothing,
                                "orientation": orientation, "page_size": size}}
        r = requests.post(f"{API}/export/pdf", json=payload, timeout=120)
        assert r.status_code == 200, r.text[:300]
        assert r.headers.get("content-type", "").startswith("application/pdf")
        assert len(r.content) > 50_000, f"PDF too small: {len(r.content)}"
        assert r.content[:4] == b"%PDF"

    def test_pdf_schematic_regression(self, route):
        rid = route["route_id"]
        payload = {"route_id": rid, "markers": [],
                   "settings": {"view_mode": "schematic"}}
        r = requests.post(f"{API}/export/pdf", json=payload, timeout=60)
        assert r.status_code == 200
        assert len(r.content) > 20_000
        assert r.content[:4] == b"%PDF"
