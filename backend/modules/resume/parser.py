"""Resume file validation, PDF/DOCX/Image parsing, Tesseract OCR, and section extraction."""

from __future__ import annotations

import io
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

import docx
import fitz
import pytesseract
from PIL import Image, ImageFilter, ImageOps
from werkzeug.utils import secure_filename

from modules.resume.config import (
    ACTION_VERBS,
    MAX_OCR_PAGES,
    MAX_PAGES,
    MIN_EXTRACTABLE_CHARS_PER_PAGE,
    MIN_OCR_CHARS,
    MIN_OCR_CONFIDENCE,
    OCR_MAX_CONCURRENT,
    OCR_TIMEOUT_SEC,
)

_OCR_SEMAPHORE = threading.Semaphore(OCR_MAX_CONCURRENT)

SECTION_PATTERNS: dict[str, re.Pattern[str]] = {
    "summary": re.compile(r"^(summary|objective|profile|about\s*me)\s*:?\s*$", re.IGNORECASE),
    "education": re.compile(r"^(education|academic\s*background|qualifications)\s*:?\s*$", re.IGNORECASE),
    "skills": re.compile(r"^(skills|technical\s*skills|core\s*competencies|technologies)\s*:?\s*$", re.IGNORECASE),
    "projects": re.compile(r"^(projects|personal\s*projects|academic\s*projects)\s*:?\s*$", re.IGNORECASE),
    "experience": re.compile(r"^(experience|work\s*experience|internships?|employment)\s*:?\s*$", re.IGNORECASE),
    "certifications": re.compile(r"^(certifications?|certificates|licenses)\s*:?\s*$", re.IGNORECASE),
    "achievements": re.compile(r"^(achievements|awards|honors|accomplishments)\s*:?\s*$", re.IGNORECASE),
    "links": re.compile(r"^(links|profiles|social\s*links)\s*:?\s*$", re.IGNORECASE),
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-()]{8,15}\d)")
LINKEDIN_RE = re.compile(r"(https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?)", re.IGNORECASE)
GITHUB_RE = re.compile(r"(https?://(?:www\.)?github\.com/[A-Za-z0-9_-]+/?)", re.IGNORECASE)
BULLET_RE = re.compile(r"^\s*(?:[-*•●▪◦]|\d+[.)])\s+(.+)$")


class ResumeParseError(Exception):
    def __init__(self, code: str, message: str, status: int = 400, fields: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.fields = fields


def _resolve_tesseract_cmd() -> str | None:
    import shutil

    env_cmd = os.getenv("TESSERACT_CMD", "").strip()
    if env_cmd and Path(env_cmd).exists():
        return env_cmd
    which_cmd = shutil.which("tesseract")
    if which_cmd:
        return which_cmd
    win_default = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if win_default.exists():
        return str(win_default)
    return None


def _configure_tesseract() -> None:
    cmd = _resolve_tesseract_cmd()
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd


def is_tesseract_available() -> bool:
    _configure_tesseract()
    cmd = getattr(pytesseract.pytesseract, "tesseract_cmd", None)
    if cmd and Path(cmd).exists():
        tessdata_eng = Path(cmd).parent / "tessdata" / "eng.traineddata"
        if not tessdata_eng.exists():
            return False
    try:
        _ = pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def detect_file_type(raw_bytes: bytes, filename: str) -> tuple[str, str]:
    """Validate file by magic bytes and return (kind, sanitized_filename)."""
    safe_name = secure_filename(filename or "resume") or "resume"
    ext = Path(safe_name).suffix.lower()

    if raw_bytes.startswith(b"%PDF-"):
        return "pdf", safe_name
    if raw_bytes.startswith(b"PK\x03\x04") and ext == ".docx":
        return "docx", safe_name
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image", safe_name
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        return "image", safe_name

    raise ResumeParseError(
        "UNSUPPORTED_TYPE",
        "Unsupported file format. Upload a PDF, DOCX, PNG, or JPG resume.",
        status=400,
        fields={"file": "must be PDF, DOCX, PNG, or JPG"},
    )


def _preprocess_pil_for_ocr(img: Image.Image) -> Image.Image:
    gray = img.convert("L")
    gray = ImageOps.autocontrast(gray)
    return gray.filter(ImageFilter.MedianFilter(size=3))


def _ocr_pil_image(img: Image.Image) -> tuple[str, float]:
    _configure_tesseract()
    processed = _preprocess_pil_for_ocr(img)

    def run_psm(psm: int) -> tuple[str, float]:
        cfg = f"--oem 1 --psm {psm}"
        data = pytesseract.image_to_data(processed, lang="eng", config=cfg, output_type=pytesseract.Output.DICT)
        words: list[str] = []
        confs: list[float] = []
        for txt, conf in zip(data.get("text", []), data.get("conf", [])):
            t = str(txt).strip()
            try:
                c = float(conf)
            except (TypeError, ValueError):
                c = -1.0
            if t and c >= 0:
                words.append(t)
                confs.append(c)
        text = pytesseract.image_to_string(processed, lang="eng", config=cfg)
        mean_conf = sum(confs) / len(confs) if confs else 0.0
        return text, mean_conf

    text, conf = run_psm(3)
    if len(text.strip()) < 80 or conf < 40.0:
        text6, conf6 = run_psm(6)
        if len(text6.strip()) > len(text.strip()):
            return text6, conf6
    return text, conf


def _clean_text(text: str) -> str:
    # Join hyphenated line breaks and normalize bullets while keeping line breaks
    text = re.sub(r"-\r?\n([a-z])", r"\1", text)
    lines = []
    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if line:
            line = re.sub(r"^[•●▪◦]\s*", "- ", line)
            lines.append(line)
    return "\n".join(lines)


def _extract_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current = "header"
    sections[current] = []
    for line in text.split("\n"):
        matched_sec = None
        for sec, pat in SECTION_PATTERNS.items():
            if pat.match(line):
                matched_sec = sec
                break
        if matched_sec:
            current = matched_sec
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items() if k != "header" and "\n".join(v).strip()}


def parse_resume_bytes(raw_bytes: bytes, filename: str) -> dict[str, Any]:
    """Parse PDF, DOCX, or image resume bytes into clean text, sections, signals, and stats."""
    kind, safe_name = detect_file_type(raw_bytes, filename)
    ocr_used = False
    ocr_pages = 0
    ocr_confs: list[float] = []
    pages_count = 1
    raw_text_parts: list[str] = []

    if kind == "pdf":
        try:
            doc = fitz.open(stream=raw_bytes, filetype="pdf")
        except Exception as exc:
            raise ResumeParseError("UNSUPPORTED_TYPE", f"Could not open PDF: {exc}", status=400) from exc

        if doc.is_encrypted:
            raise ResumeParseError(
                "ENCRYPTED_PDF",
                "Encrypted or password-protected PDFs are not supported. Export an unlocked PDF.",
                status=400,
                fields={"file": "encrypted PDF"},
            )

        pages_count = len(doc)
        if pages_count > MAX_PAGES:
            raise ResumeParseError(
                "TOO_MANY_PAGES",
                f"Resume has {pages_count} pages; maximum allowed is {MAX_PAGES}.",
                status=400,
                fields={"file": f"max {MAX_PAGES} pages"},
            )

        ocr_deadline = time.monotonic() + OCR_TIMEOUT_SEC
        for page_idx, page in enumerate(doc):
            txt = page.get_text("text") or ""
            if len(txt.strip()) >= MIN_EXTRACTABLE_CHARS_PER_PAGE:
                raw_text_parts.append(txt)
            else:
                if ocr_pages >= MAX_OCR_PAGES:
                    continue
                if not is_tesseract_available():
                    raise ResumeParseError(
                        "OCR_UNAVAILABLE",
                        "Scanned PDF detected, but Tesseract OCR is not installed on the server. Please upload a text-based PDF or DOCX.",
                        status=503,
                    )
                if time.monotonic() > ocr_deadline:
                    raise ResumeParseError("PARSE_TIMEOUT", "OCR timed out.", status=504)
                ocr_used = True
                ocr_pages += 1
                with _OCR_SEMAPHORE:
                    pix = page.get_pixmap(dpi=300)
                    pil_img = Image.open(io.BytesIO(pix.tobytes("png")))
                    ocr_txt, conf = _ocr_pil_image(pil_img)
                    raw_text_parts.append(ocr_txt)
                    ocr_confs.append(conf)

    elif kind == "docx":
        doc = docx.Document(io.BytesIO(raw_bytes))
        for p in doc.paragraphs:
            if p.text.strip():
                raw_text_parts.append(p.text)
        for tbl in doc.tables:
            for row in tbl.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    raw_text_parts.append(" | ".join(cells))
        pages_count = max(1, round(len("\n".join(raw_text_parts).split()) / 420))

    elif kind == "image":
        if not is_tesseract_available():
            raise ResumeParseError(
                "OCR_UNAVAILABLE",
                "Image resume uploaded, but Tesseract OCR is not installed on the server. Please upload a text-based PDF or DOCX.",
                status=503,
            )
        ocr_used = True
        ocr_pages = 1
        with _OCR_SEMAPHORE:
            pil_img = Image.open(io.BytesIO(raw_bytes))
            ocr_txt, conf = _ocr_pil_image(pil_img)
            raw_text_parts.append(ocr_txt)
            ocr_confs.append(conf)

    clean_text = _clean_text("\n".join(raw_text_parts))
    mean_ocr_conf = round(sum(ocr_confs) / len(ocr_confs), 2) if ocr_confs else None

    if ocr_used and ((mean_ocr_conf is not None and mean_ocr_conf < MIN_OCR_CONFIDENCE) or len(clean_text) < MIN_OCR_CHARS):
        raise ResumeParseError(
            "OCR_UNREADABLE",
            "Could not read the scanned resume clearly. Please upload a sharper, higher-resolution scan or a text-based PDF.",
            status=422,
        )

    sections = _extract_sections(clean_text)
    words = clean_text.split()
    bullets: list[str] = []
    for line in clean_text.split("\n"):
        m = BULLET_RE.match(line)
        if m:
            bullets.append(m.group(1).strip())

    action_bullets = sum(1 for b in bullets if b.split()[0].lower().strip(",.:;") in ACTION_VERBS) if bullets else 0
    quant_bullets = sum(1 for b in bullets if re.search(r"\d+%?", b)) if bullets else 0

    linkedin_match = LINKEDIN_RE.search(clean_text)
    github_match = GITHUB_RE.search(clean_text)

    signals = {
        "has_email": bool(EMAIL_RE.search(clean_text)),
        "has_phone": bool(PHONE_RE.search(clean_text)),
        "has_linkedin": bool(linkedin_match),
        "has_github": bool(github_match),
    }
    detected_links = {
        "linkedin": linkedin_match.group(1) if linkedin_match else None,
        "github": github_match.group(1) if github_match else None,
    }
    stats = {
        "pages": pages_count,
        "words": len(words),
        "bullets": len(bullets),
        "action_verb_pct": round((action_bullets / len(bullets)) * 100.0, 1) if bullets else 0.0,
        "quantified_pct": round((quant_bullets / len(bullets)) * 100.0, 1) if bullets else 0.0,
        "ocr_used": ocr_used,
        "ocr_pages": ocr_pages,
        "ocr_confidence": mean_ocr_conf,
    }

    return {
        "safe_filename": safe_name,
        "kind": kind,
        "text": clean_text,
        "sections": sections,
        "signals": signals,
        "detected_links": detected_links,
        "stats": stats,
    }
