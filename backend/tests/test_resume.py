"""Tests for Module 1 (Resume ATS: parsing, OCR, scoring, GridFS, ownership, timing)."""

from __future__ import annotations

import io
import os
import sys
import time
from pathlib import Path
from typing import Any

import docx
import fitz
import pytest
from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import create_app
from modules.resume.parser import is_tesseract_available
from modules.skills.mapper import get_skills_mapper
from tests.test_smoke import FakeDB as BaseFakeDB


class ResumeFakeCollection:
    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []

    def create_index(self, *_a, **_k) -> None:
        return None

    def _matches(self, doc: dict[str, Any], query: dict[str, Any]) -> bool:
        for k, v in query.items():
            if isinstance(v, dict) and "$in" in v:
                if doc.get(k) not in v["$in"]:
                    return False
            elif doc.get(k) != v:
                return False
        return True

    def find_one(self, query: dict[str, Any], projection: dict[str, int] | None = None):
        for doc in self.docs:
            if self._matches(doc, query):
                return self._project(doc, projection)
        return None

    def find(self, query: dict[str, Any], projection: dict[str, int] | None = None):
        return [self._project(d, projection) for d in self.docs if self._matches(d, query)]

    def insert_one(self, doc: dict[str, Any]) -> None:
        self.docs.append(dict(doc))

    def update_one(self, query: dict[str, Any], update: dict[str, Any], upsert: bool = False) -> None:
        for idx, doc in enumerate(self.docs):
            if self._matches(doc, query):
                new_doc = dict(doc)
                for k, v in update.get("$set", {}).items():
                    if "." in k:
                        top, sub = k.split(".", 1)
                        new_doc.setdefault(top, {})
                        if isinstance(new_doc[top], dict):
                            new_doc[top][sub] = v
                    else:
                        new_doc[k] = v
                self.docs[idx] = new_doc
                return
        if upsert:
            self.docs.append({**query, **update.get("$set", {})})

    def delete_many(self, query: dict[str, Any]) -> None:
        self.docs = [d for d in self.docs if not self._matches(d, query)]

    @staticmethod
    def _project(doc: dict[str, Any], projection: dict[str, int] | None) -> dict[str, Any]:
        if not projection:
            return dict(doc)
        inc = [k for k, v in projection.items() if v == 1]
        exc = {k for k, v in projection.items() if v == 0}
        if inc:
            return {k: doc.get(k) for k in inc if k in doc}
        return {k: v for k, v in doc.items() if k not in exc}


class FakeResumeDB(BaseFakeDB):
    def __init__(self) -> None:
        super().__init__()
        self._cols = {}

    def __getitem__(self, name: str):
        return self._cols.setdefault(name, ResumeFakeCollection())


def _make_pdf_bytes(lines: list[str], pages: int = 1, encrypt: bool = False) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for p in range(pages):
        y = 780
        for line in lines:
            c.drawString(50, y, line)
            y -= 16
            if y < 60:
                break
        if p < pages - 1:
            c.showPage()
    c.save()
    raw = buf.getvalue()
    if encrypt:
        doc = fitz.open(stream=raw, filetype="pdf")
        out = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="secret", user_pw="secret")
        doc.close()
        return out
    return raw


def _make_docx_bytes(lines: list[str]) -> bytes:
    d = docx.Document()
    for line in lines:
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _make_image_pdf_bytes(lines: list[str]) -> bytes:
    img = Image.new("RGB", (1000, 1200), "white")
    draw = ImageDraw.Draw(img)
    y = 40
    for line in lines:
        draw.text((40, y), line, fill="black")
        y += 28
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=img_buf.getvalue())
    out = doc.tobytes()
    doc.close()
    return out


GOOD_LINES = [
    "Aarav Sharma | aarav.sharma@example.edu | github.com/aarav-dev | linkedin.com/in/aarav-sharma",
    "Education",
    "B.Tech Computer Science, 2022 - 2026, CGPA 8.7",
    "Skills",
    "Python, JavaScript, React, Flask, MongoDB, SQL, Docker, Git, REST API, Critical Thinking",
    "Projects",
    "- Built CareerGPT REST API serving 400+ requests/day with 35% lower latency",
    "- Engineered React dashboard with real-time Socket.IO analytics across 6 modules",
    "Experience",
    "- Developed automated pytest test suites cutting regression bugs by 45%",
    "- Deployed containerized Flask microservices using Docker and CI/CD pipelines",
]

WEAK_LINES = [
    "Resume of Kiran",
    "Worked on some college websites and helped with database work.",
    "Responsible for basic coding tasks.",
]


@pytest.fixture()
def client():
    db = FakeResumeDB()
    models_dir = str((BACKEND_ROOT.parent / "resources" / "models").resolve())
    db["onet_roles"].insert_one({
        "soc_code": "15-1252.00",
        "title": "Software Developers",
        "description": "Research, design, and develop computer and network software or specialized utility programs.",
        "is_tech": True,
    })
    get_skills_mapper(models_dir).warm_up()
    app = create_app({
        "TESTING": True,
        "JWT_SECRET_KEY": "test-jwt-secret-key-for-pytest-32bytes",
        "TEST_DB": db,
        "MODELS_DIR": models_dir,
    })
    return app.test_client()


def _auth_headers(client, email: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={"name": "Test User", "email": email, "password": "Password123"},
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.get_json()['token']}"}


def test_resume_good_vs_weak_jd_and_skill_bump(client):
    h = _auth_headers(client, "usera@example.edu")
    good_pdf = _make_pdf_bytes(GOOD_LINES)
    weak_pdf = _make_pdf_bytes(WEAK_LINES)

    t0 = time.perf_counter()
    r_good = client.post(
        "/api/resume/analyze",
        headers=h,
        data={"target_role_soc": "15-1252.00", "file": (io.BytesIO(good_pdf), "good.pdf")},
        content_type="multipart/form-data",
    )
    elapsed = time.perf_counter() - t0
    assert r_good.status_code == 200
    good_data = r_good.get_json()
    print(f"Warm 2-page/1-page resume analyze time: {elapsed:.3f}s")
    assert elapsed < 3.0
    assert "education" in good_data["sections_found"]
    assert "skills" in good_data["sections_found"]
    assert good_data["stats"]["ocr_used"] is False

    r_weak = client.post(
        "/api/resume/analyze",
        headers=h,
        data={"target_role_soc": "15-1252.00", "file": (io.BytesIO(weak_pdf), "weak.pdf")},
        content_type="multipart/form-data",
    )
    assert r_weak.status_code == 200
    weak_data = r_weak.get_json()
    assert good_data["ats_score"] > weak_data["ats_score"]

    # Adding a missing technology skill increases skill_coverage, while general skills go to soft_skills_mentioned
    missing_tech = weak_data["missing_keywords"][0]["name"]
    boosted_pdf = _make_pdf_bytes(WEAK_LINES + ["Skills", f"{missing_tech}, Docker, C++, Critical Thinking"])
    r_boost = client.post(
        "/api/resume/analyze",
        headers=h,
        data={"target_role_soc": "15-1252.00", "file": (io.BytesIO(boosted_pdf), "boost.pdf")},
        content_type="multipart/form-data",
    )
    assert r_boost.status_code == 200
    boost_data = r_boost.get_json()
    assert boost_data["breakdown"]["skill_coverage"]["score"] > weak_data["breakdown"]["skill_coverage"]["score"]
    assert "Critical Thinking" in boost_data["soft_skills_mentioned"]

    # JD mode
    long_jd = " ".join(["Looking for a Software Developer skilled in Python, Flask, React, MongoDB, Docker, SQL, and Git to build scalable APIs."] * 5)
    r_jd = client.post(
        "/api/resume/analyze",
        headers=h,
        json={"resume_id": good_data["resume_id"], "jd_text": long_jd},
    )
    assert r_jd.status_code == 200
    assert r_jd.get_json()["target_mode"] == "jd"


def test_validation_dedup_ownership_and_delete(client):
    ha = _auth_headers(client, "ownera@example.edu")
    hb = _auth_headers(client, "ownerb@example.edu")

    # Wrong magic bytes
    r_bad = client.post(
        "/api/resume/analyze",
        headers=ha,
        data={"target_role_soc": "15-1252.00", "file": (io.BytesIO(b"not a pdf"), "fake.pdf")},
        content_type="multipart/form-data",
    )
    assert r_bad.status_code == 400
    assert r_bad.get_json()["error"]["code"] == "UNSUPPORTED_TYPE"

    # Encrypted PDF
    enc_pdf = _make_pdf_bytes(GOOD_LINES, encrypt=True)
    r_enc = client.post(
        "/api/resume/analyze",
        headers=ha,
        data={"target_role_soc": "15-1252.00", "file": (io.BytesIO(enc_pdf), "enc.pdf")},
        content_type="multipart/form-data",
    )
    assert r_enc.status_code == 400
    assert r_enc.get_json()["error"]["code"] == "ENCRYPTED_PDF"

    # Too many pages (9)
    many_pdf = _make_pdf_bytes(GOOD_LINES, pages=9)
    r_many = client.post(
        "/api/resume/analyze",
        headers=ha,
        data={"target_role_soc": "15-1252.00", "file": (io.BytesIO(many_pdf), "many.pdf")},
        content_type="multipart/form-data",
    )
    assert r_many.status_code == 400
    assert r_many.get_json()["error"]["code"] == "TOO_MANY_PAGES"

    # DOCX + duplicate upload reuse
    docx_bytes = _make_docx_bytes(GOOD_LINES)
    r1 = client.post(
        "/api/resume/analyze",
        headers=ha,
        data={"target_role_soc": "15-1252.00", "file": (io.BytesIO(docx_bytes), "good.docx")},
        content_type="multipart/form-data",
    )
    r2 = client.post(
        "/api/resume/analyze",
        headers=ha,
        data={"target_role_soc": "15-1252.00", "file": (io.BytesIO(docx_bytes), "good_copy.docx")},
        content_type="multipart/form-data",
    )
    assert r1.status_code == 200 and r2.status_code == 200
    rid = r1.get_json()["resume_id"]
    assert r2.get_json()["resume_id"] == rid

    # Ownership isolation
    assert client.get(f"/api/resume/{rid}/file", headers=hb).status_code == 404
    assert client.get(f"/api/resume/analysis/{r1.get_json()['analysis_id']}", headers=hb).status_code == 404
    assert client.delete(f"/api/resume/{rid}", headers=hb).status_code == 404

    # Owner download & delete
    assert client.get(f"/api/resume/{rid}/file", headers=ha).status_code == 200
    assert client.delete(f"/api/resume/{rid}", headers=ha).status_code == 200
    assert client.get("/api/resume/list", headers=ha).get_json()["resumes"] == []


def test_mern_good_vs_weak_full_stack(client):
    h = _auth_headers(client, "mern@example.edu")
    mern_good_lines = [
        "Rohan Verma | rohan.verma@example.edu | github.com/rohan-mern | linkedin.com/in/rohan-verma",
        "Education",
        "B.Tech Computer Science, 2022 - 2026, CGPA 8.5",
        "Skills",
        "MongoDB, Express.js, React, Node.js, JavaScript, TypeScript, HTML, CSS, REST API, Git, Docker, SQL",
        "Projects",
        "- Built full-stack MERN e-commerce platform handling 600+ daily users with 40% faster API response",
        "- Implemented JWT auth, MongoDB aggregation pipelines, and React hooks across 14 screens",
        "Experience",
        "- Developed Node.js microservices and automated Jest tests reducing production bugs by 30%",
    ]
    mern_weak_lines = [
        "Resume of Arjun",
        "Worked on college mini project using computers and websites.",
        "Helped with some coding.",
    ]
    fullstack_jd = " ".join([
        "We are hiring a Full Stack Developer proficient in MongoDB, Express.js, React, Node.js, JavaScript, TypeScript, HTML, CSS, REST API, Git, and Docker to build scalable web applications."
    ] * 4)

    r_good = client.post(
        "/api/resume/analyze",
        headers=h,
        data={"jd_text": fullstack_jd, "file": (io.BytesIO(_make_pdf_bytes(mern_good_lines)), "mern_good.pdf")},
        content_type="multipart/form-data",
    )
    r_weak = client.post(
        "/api/resume/analyze",
        headers=h,
        data={"jd_text": fullstack_jd, "file": (io.BytesIO(_make_pdf_bytes(mern_weak_lines)), "mern_weak.pdf")},
        content_type="multipart/form-data",
    )
    assert r_good.status_code == 200 and r_weak.status_code == 200
    good_score = r_good.get_json()["ats_score"]
    weak_score = r_weak.get_json()["ats_score"]
    print(f"MERN vs Full Stack Developer (JD) -> good={good_score}/100, weak={weak_score}/100")
    assert good_score - weak_score >= 30


def test_mern_good_vs_weak_full_stack_track(client):
    h = _auth_headers(client, "merntrack@example.edu")
    mern_good_lines = [
        "Rohan Verma | rohan.verma@example.edu | github.com/rohan-mern | linkedin.com/in/rohan-verma",
        "Education",
        "B.Tech Computer Science, 2022 - 2026, CGPA 8.5",
        "Skills",
        "MongoDB, Express.js, React, Node.js, JavaScript, TypeScript, HTML, CSS, REST API, Git, Docker, SQL, AWS, Python",
        "Projects",
        "- Built full-stack MERN e-commerce platform handling 600+ daily users with 40% faster API response",
        "- Implemented JWT auth, MongoDB aggregation pipelines, and React hooks across 14 screens",
        "Experience",
        "- Developed Node.js microservices and automated Jest tests reducing production bugs by 30%",
    ]
    mern_weak_lines = [
        "Resume of Arjun",
        "Worked on college mini project using computers and websites.",
        "Helped with some coding.",
    ]
    r_good = client.post(
        "/api/resume/analyze",
        headers=h,
        data={"target_role_soc": "track:full-stack", "file": (io.BytesIO(_make_pdf_bytes(mern_good_lines)), "mern_good_t.pdf")},
        content_type="multipart/form-data",
    )
    r_weak = client.post(
        "/api/resume/analyze",
        headers=h,
        data={"target_role_soc": "track:full-stack", "file": (io.BytesIO(_make_pdf_bytes(mern_weak_lines)), "mern_weak_t.pdf")},
        content_type="multipart/form-data",
    )
    assert r_good.status_code == 200 and r_weak.status_code == 200
    g = r_good.get_json()
    w = r_weak.get_json()
    assert g["target_mode"] == "track"
    assert g["target_n_postings"] and g["target_n_postings"] > 0
    print(f"MERN vs Full Stack Track (track:full-stack) -> good={g['ats_score']}/100, weak={w['ats_score']}/100")
    assert g["ats_score"] - w["ats_score"] >= 30


def test_skills_hygiene_computer_science_and_display_names():
    from modules.skills.mapper import get_display_name, get_skills_mapper

    text = (
        "B.Tech Computer Science and Engineering. "
        "Handled System Monitoring, Team Management, and Communication Skills. "
        "Tech: CSS, AWS, Node.js, C++, Python."
    )
    extracted = get_skills_mapper().extract_skills(text)
    found_low = {s.lower() for s in extracted}
    found_disp = {get_display_name(s) for s in extracted}
    for bad in ("science", "monitoring", "management", "communication"):
        assert bad not in found_low, f"Stoplisted generic word '{bad}' should not be extracted"
    for good_disp in ("CSS", "AWS", "Node.js", "C++", "Python"):
        assert good_disp in found_disp, f"Expected tech skill '{good_disp}' in {found_disp}"

    assert get_display_name("css") == "CSS"
    assert get_display_name("cascading style sheets css") == "CSS"
    assert get_display_name("aws") == "AWS"
    assert get_display_name("amazon web services") == "AWS"
    assert get_display_name("ios") == "iOS"
    assert get_display_name("bitbucket") == "Bitbucket"
    assert get_display_name("node.js") == "Node.js"


def test_role_search_tracks_and_queries(client):
    h = _auth_headers(client, "rolesearch@example.edu")
    for q, expected_first in [
        ("mern stack developer", "track:full-stack"),
        ("sde", "track:sde"),
        ("data analyst", "track:data-analyst"),
    ]:
        r = client.get(f"/api/roles?q={q}", headers=h)
        assert r.status_code == 200
        roles = r.get_json()
        assert isinstance(roles, list) and len(roles) >= 1
        assert roles[0]["soc_code"] == expected_first
        assert roles[0]["kind"] == "track"

    r_py = client.get("/api/roles?q=python", headers=h)
    assert r_py.status_code == 200
    py_roles = r_py.get_json()
    assert len(py_roles) >= 1
    assert any(role["is_tech"] for role in py_roles)

    r_none = client.get("/api/roles?q=zzzznotarole", headers=h)
    assert r_none.status_code == 200
    assert r_none.get_json() == []


@pytest.mark.skipif(not is_tesseract_available(), reason="Tesseract OCR not installed on host")
def test_ocr_scanned_pdf_and_blank_image(client):
    h = _auth_headers(client, "ocruser@example.edu")
    scanned_pdf = _make_image_pdf_bytes(GOOD_LINES)
    r_ocr = client.post(
        "/api/resume/analyze",
        headers=h,
        data={"target_role_soc": "15-1252.00", "file": (io.BytesIO(scanned_pdf), "scanned.pdf")},
        content_type="multipart/form-data",
    )
    assert r_ocr.status_code == 200
    assert r_ocr.get_json()["stats"]["ocr_used"] is True

    blank_img = io.BytesIO()
    Image.new("RGB", (400, 400), "white").save(blank_img, format="PNG")
    r_blank = client.post(
        "/api/resume/analyze",
        headers=h,
        data={"target_role_soc": "15-1252.00", "file": (io.BytesIO(blank_img.getvalue()), "blank.png")},
        content_type="multipart/form-data",
    )
    assert r_blank.status_code == 422
    assert r_blank.get_json()["error"]["code"] == "OCR_UNREADABLE"
