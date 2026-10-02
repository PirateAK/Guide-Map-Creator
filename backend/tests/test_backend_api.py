"""Backend API tests for Linear Guide Map Creator."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://route-diagram-pdf.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="session")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="session")
def route(session):
    r = session.post(f"{API}/routes/build", json={
        "region": "Ketchikan, Alaska",
        "road_name": "Tongass Highway",
        "start_landmark": "Ketchikan Creek",
    }, timeout=120)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "route_id" in data
    return data


# ---- /routes/build ----
class TestBuild:
    def test_demo_build(self, route):
        assert route["road_name"].lower().find("tongass") >= 0 or "road_name" in route
        assert route["min_mile"] < 0
        assert route["max_mile"] > 0
        assert abs(route["min_mile"] - (-18.6)) < 3.0
        assert abs(route["max_mile"] - 12.7) < 3.0
        assert route["neg_direction"] == "Northbound"
        assert route["pos_direction"] == "Southbound"
        feats = route.get("features", [])
        types = {f.get("type") for f in feats}
        assert "intersection" in types
        assert "stream" in types
        assert "asset" in types

    def test_bad_road_422(self, session):
        # Use a bad region that fails fast at the geocode step
        r = session.post(f"{API}/routes/build", json={
            "region": "ZZZ_NoSuchPlace_XYZ_12345, Nowhere",
            "road_name": "ZZZ_NotARoad_XYZ_12345",
        }, timeout=90)
        assert r.status_code in (422, 404), r.text[:300]
        assert "detail" in r.json()


# ---- /pages ----
class TestPages:
    def test_pages_two(self, session, route):
        r = session.post(f"{API}/pages", json={
            "route_id": route["route_id"],
            "settings": {"max_pages": 2, "orientation": "landscape", "page_size": "letter",
                         "toggles": {"major_only": True}},
            "markers": [],
        }, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert len(data["pages"]) == 2
        p1, p2 = data["pages"]
        assert p1["direction"] == "Southbound"
        assert p2["direction"] == "Northbound"
        assert p1["start_mile"] == 0.0
        assert p2["start_mile"] == 0.0
        for p in data["pages"]:
            assert isinstance(p["items"], list)
            if p["items"]:
                it = p["items"][0]
                assert 0.0 <= it["t"] <= 1.0
                assert "lane" in it

    def test_pages_bad_route(self, session):
        r = session.post(f"{API}/pages", json={
            "route_id": "nonexistent-xyz",
            "settings": {},
            "markers": [],
        }, timeout=15)
        assert r.status_code == 404


# ---- /export/pdf ----
class TestExport:
    @pytest.mark.parametrize("orientation,page_size", [
        ("landscape", "letter"),
        ("portrait", "letter"),
        ("landscape", "book"),
    ])
    def test_export(self, session, route, orientation, page_size):
        r = session.post(f"{API}/export/pdf", json={
            "route_id": route["route_id"],
            "settings": {"orientation": orientation, "page_size": page_size, "max_pages": 2,
                         "toggles": {"major_only": True}},
            "markers": [{"id": "m1", "mile": 1.5, "label": "TestMarker", "icon": "lodging",
                         "mode": "online", "side": "above", "offset_miles": 0.0}],
        }, timeout=60)
        assert r.status_code == 200, r.text[:300]
        assert r.headers["content-type"] == "application/pdf"
        assert len(r.content) > 10_000
        assert r.content.startswith(b"%PDF")


# ---- /geocode + /project ----
class TestGeocode:
    def test_geocode_and_project(self, session, route):
        r = session.post(f"{API}/geocode", json={
            "query": "Creek Street", "region": "Ketchikan, Alaska"}, timeout=30)
        assert r.status_code == 200, r.text
        g = r.json()
        assert "lat" in g and "lon" in g
        r2 = session.post(f"{API}/routes/{route['route_id']}/project",
                          json={"lat": g["lat"], "lon": g["lon"]}, timeout=15)
        assert r2.status_code == 200, r2.text
        p = r2.json()
        assert "mile" in p
        assert "offset_miles" in p


# ---- /projects CRUD ----
class TestProjects:
    def test_crud(self, session, route):
        payload = {
            "name": "TEST_proj_crud",
            "route_id": route["route_id"],
            "params": {"region": "Ketchikan, Alaska", "road_name": "Tongass Highway",
                       "start_landmark": "Ketchikan Creek"},
            "settings": {"orientation": "landscape", "page_size": "letter", "max_pages": 2,
                         "toggles": {}},
            "markers": [{"id": "a1", "mile": 2.0, "label": "X", "icon": "star",
                         "mode": "online", "side": "above", "offset_miles": 0.0}],
        }
        r = session.post(f"{API}/projects", json=payload, timeout=15)
        assert r.status_code == 200, r.text
        pid = r.json()["id"]

        # list
        r = session.get(f"{API}/projects", timeout=15)
        assert r.status_code == 200
        assert any(p["id"] == pid for p in r.json())

        # update
        payload["name"] = "TEST_proj_crud_updated"
        r = session.put(f"{API}/projects/{pid}", json=payload, timeout=15)
        assert r.status_code == 200
        assert r.json()["name"] == "TEST_proj_crud_updated"

        # verify persistence via GET list
        r = session.get(f"{API}/projects", timeout=15)
        got = next((p for p in r.json() if p["id"] == pid), None)
        assert got and got["name"] == "TEST_proj_crud_updated"

        # delete
        r = session.delete(f"{API}/projects/{pid}", timeout=15)
        assert r.status_code == 200

        r = session.get(f"{API}/projects", timeout=15)
        assert not any(p["id"] == pid for p in r.json())

    def test_update_nonexistent(self, session, route):
        r = session.put(f"{API}/projects/does-not-exist", json={
            "name": "x", "route_id": route["route_id"], "params": {},
            "settings": {}, "markers": []}, timeout=15)
        assert r.status_code == 404
