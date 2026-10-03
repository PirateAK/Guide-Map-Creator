"""Iteration 10 — Guide Book Builder backend tests."""
import io
import os
import pytest
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = BASE + "/api"


@pytest.fixture(scope="module")
def seed_projects():
    r = requests.post(f"{API}/demo/seed")
    assert r.status_code == 200
    return r.json()


@pytest.fixture
def session():
    s = requests.Session()
    s.headers["Content-Type"] = "application/json"
    yield s


# --------- Books CRUD ----------
class TestBooksCRUD:
    def test_create_list_get(self, session, seed_projects):
        payload = {"name": "TEST_book_crud", "page_size": "book", "font": "serif",
                   "front_cover": {"blocks": []}, "back_cover": {"blocks": []}, "pages": []}
        r = session.post(f"{API}/books", json=payload)
        assert r.status_code == 200
        bid = r.json()["id"]
        assert r.json()["name"] == "TEST_book_crud"

        lst = session.get(f"{API}/books").json()
        found = [b for b in lst if b["id"] == bid]
        assert found and found[0]["n_pages"] == 0

        g = session.get(f"{API}/books/{bid}")
        assert g.status_code == 200
        d = g.json()
        assert d["front_cover"] == {"blocks": []}
        assert d["back_cover"] == {"blocks": []}
        assert d["pages"] == []

        # cleanup
        session.delete(f"{API}/books/{bid}")

    def test_update_persists(self, session):
        c = session.post(f"{API}/books", json={"name": "TEST_up", "page_size": "letter", "font": "sans"}).json()
        bid = c["id"]
        new = {"name": "TEST_up_renamed", "page_size": "letter", "font": "sans",
               "front_cover": {"blocks": [{"id": "a1", "kind": "text", "x": 0.1, "y": 0.2, "w": 0.5, "text": "Hello", "size": "title"}]},
               "back_cover": {"blocks": []},
               "pages": [{"id": "p1", "type": "text", "blocks": [], "project_id": None}]}
        u = session.put(f"{API}/books/{bid}", json=new)
        assert u.status_code == 200
        g = session.get(f"{API}/books/{bid}").json()
        assert g["name"] == "TEST_up_renamed"
        assert g["front_cover"]["blocks"][0]["text"] == "Hello"
        assert len(g["pages"]) == 1
        session.delete(f"{API}/books/{bid}")

    def test_404_unknown(self, session):
        assert session.get(f"{API}/books/does-not-exist").status_code == 404
        assert session.put(f"{API}/books/does-not-exist",
                           json={"name": "x"}).status_code == 404

    def test_delete(self, session):
        bid = session.post(f"{API}/books", json={"name": "TEST_del"}).json()["id"]
        assert session.delete(f"{API}/books/{bid}").status_code == 200
        assert session.get(f"{API}/books/{bid}").status_code == 404


# --------- Book export ----------
def _count_pdf_pages(data: bytes) -> int:
    # count PDF /Type /Page objects — robust enough for matplotlib output
    try:
        from pypdf import PdfReader
    except Exception:
        from PyPDF2 import PdfReader
    return len(PdfReader(io.BytesIO(data)).pages)


class TestBookExport:
    @pytest.fixture
    def fixture_book(self, session, seed_projects):
        payload = {
            "name": "TEST_export_book",
            "page_size": "book", "font": "serif",
            "front_cover": {"blocks": [
                {"id": "t1", "kind": "text", "x": 0.1, "y": 0.3, "w": 0.8,
                 "text": "My Guide", "size": "title", "align": "center", "color": "#0F172A"}
            ]},
            "back_cover": {"blocks": [
                {"id": "t2", "kind": "text", "x": 0.1, "y": 0.5, "w": 0.8,
                 "text": "The End", "size": "body"}
            ]},
            "pages": [
                {"id": "p1", "type": "text", "blocks": [
                    {"id": "b1", "kind": "text", "x": 0.1, "y": 0.1, "w": 0.8,
                     "text": "Intro paragraph line.", "size": "body"}
                ], "project_id": None},
                {"id": "p2", "type": "map", "blocks": [], "project_id": "demo-project-strip"},
                {"id": "p3", "type": "map", "blocks": [], "project_id": "demo-project-area"},
                {"id": "p4", "type": "map", "blocks": [], "project_id": "no-such-project-xyz"},
            ],
        }
        r = session.post(f"{API}/books", json=payload)
        assert r.status_code == 200, r.text
        bid = r.json()["id"]
        yield bid
        session.delete(f"{API}/books/{bid}")

    def test_export_digital(self, session, fixture_book):
        r = session.post(f"{API}/books/{fixture_book}/export", json={"mode": "digital"})
        assert r.status_code == 200, r.text
        assert r.headers["content-type"] == "application/pdf"
        n = _count_pdf_pages(r.content)
        # 1 front + 1 text + strip (cover + 2 pages = 3) + 1 area + 1 placeholder + 1 back = 8
        assert n >= 7, f"expected >=7 pages, got {n}"
        print(f"digital pages = {n}")

    def test_export_print_even_back(self, session, fixture_book):
        r = session.post(f"{API}/books/{fixture_book}/export", json={"mode": "print"})
        assert r.status_code == 200
        n = _count_pdf_pages(r.content)
        # Back cover must land on an even page
        assert n % 2 == 0, f"print PDF has odd {n} pages — back cover not even"
        print(f"print pages = {n}")

    def test_export_404(self, session):
        r = session.post(f"{API}/books/nope/export", json={"mode": "digital"})
        assert r.status_code == 404


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v", "-s"]))
