"""Measure API cold/warm p50/p95 timings, RSS memory with all models loaded, and interview latency budget."""

from __future__ import annotations

import io
import json
import os
import sys
import time
from ctypes import POINTER, Structure, byref, c_size_t, sizeof, windll
from ctypes.wintypes import DWORD, HANDLE
from pathlib import Path

import numpy as np

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import llm_client
from app import create_app
from tests.test_smoke import FakeDB


class _PROCESS_MEMORY_COUNTERS(Structure):
    _fields_ = [
        ("cb", DWORD),
        ("PageFaultCount", DWORD),
        ("PeakWorkingSetSize", c_size_t),
        ("WorkingSetSize", c_size_t),
        ("QuotaPeakPagedPoolUsage", c_size_t),
        ("QuotaPagedPoolUsage", c_size_t),
        ("QuotaPeakNonPagedPoolUsage", c_size_t),
        ("QuotaNonPagedPoolUsage", c_size_t),
        ("PagefileUsage", c_size_t),
        ("PeakPagefileUsage", c_size_t),
    ]


def get_rss_mb() -> float:
    pmc = _PROCESS_MEMORY_COUNTERS()
    pmc.cb = sizeof(_PROCESS_MEMORY_COUNTERS)
    h = windll.kernel32.GetCurrentProcess()
    if windll.psapi.GetProcessMemoryInfo(HANDLE(h), byref(pmc), pmc.cb):
        return round(pmc.WorkingSetSize / (1024 * 1024), 1)
    return 0.0


def _pct(vals: list[float], p: float) -> float:
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(round((p / 100.0) * (len(s) - 1)))))
    return round(s[idx], 1)


def main() -> None:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["CAREERGPT_NO_LLM"] = "1"

    fake_db = FakeDB()
    app = create_app({"TESTING": True, "JWT_SECRET_KEY": "bench-secret-key-at-least-32-bytes!", "TEST_DB": fake_db})
    client = app.test_client()

    # Mock LLM so timings measure our backend overhead deterministically
    llm_client.generate_json = lambda **_kw: (None, {"error": "bench_offline"})

    rss_boot = get_rss_mb()

    # Load all heavy models explicitly
    from modules.interview.emotion import get_emotion_predictor
    from modules.interview.stt import get_vosk_model, get_whisper_model
    from modules.jobs.engine import get_jobs_index
    from modules.skills.mapper import get_skills_mapper

    t0 = time.perf_counter()
    get_skills_mapper().warm_up()
    get_jobs_index().warm_up()
    get_emotion_predictor()
    get_whisper_model()
    get_vosk_model()
    warmup_s = round(time.perf_counter() - t0, 2)
    rss_loaded = get_rss_mb()

    # Register & seed user
    reg = client.post("/api/auth/register", json={"name": "Bench User", "email": "bench@example.edu", "password": "Password123!"})
    headers = {"Authorization": f"Bearer {reg.get_json()['token']}"}
    client.put(
        "/api/profile",
        headers=headers,
        json={"cgpa": 8.6, "branch": "CSE", "backlogs": 0, "internships": 1, "target_role_soc": "15-1252.00", "target_role_title": "Software Developers", "consent_camera_mic": True},
    )

    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 750, "Skills: Python, React, TypeScript, Node.js, PostgreSQL, Docker, Git")
    c.drawString(72, 730, "Projects: Built a full stack web app with REST APIs reducing latency by 30%")
    c.save()
    pdf_bytes = buf.getvalue()

    def time_endpoint(name: str, fn, n_warm: int = 30):
        t_c0 = time.perf_counter()
        fn()
        cold_ms = round((time.perf_counter() - t_c0) * 1000.0, 1)
        warm_times = []
        for _ in range(n_warm):
            t_w0 = time.perf_counter()
            fn()
            warm_times.append((time.perf_counter() - t_w0) * 1000.0)
        p50 = _pct(warm_times, 50)
        p95 = _pct(warm_times, 95)
        print(f"  {name:26s} | cold={cold_ms:7.1f}ms | warm_p50={p50:6.1f}ms | warm_p95={p95:6.1f}ms")
        return {"endpoint": name, "cold_ms": cold_ms, "warm_p50_ms": p50, "warm_p95_ms": p95}

    print(f"RSS boot={rss_boot} MB | RSS all models loaded={rss_loaded} MB (warmup={warmup_s}s)")
    results = []
    results.append(time_endpoint("GET /api/health", lambda: client.get("/api/health")))
    results.append(time_endpoint("GET /api/auth/me", lambda: client.get("/api/auth/me", headers=headers)))
    results.append(time_endpoint("GET /api/roles?q=software", lambda: client.get("/api/roles?q=software", headers=headers)))
    results.append(time_endpoint("GET /api/profile/full", lambda: client.get("/api/profile/full", headers=headers)))
    results.append(
        time_endpoint(
            "POST /api/resume/analyze",
            lambda: client.post("/api/resume/analyze", headers=headers, data={"file": (io.BytesIO(pdf_bytes), "r.pdf"), "track": "full-stack"}, content_type="multipart/form-data"),
        )
    )
    results.append(time_endpoint("POST /api/jobs/recommend", lambda: client.post("/api/jobs/recommend", headers=headers, json={"k": 10})))
    results.append(time_endpoint("POST /api/skillgap/analyze", lambda: client.post("/api/skillgap/analyze", headers=headers, json={"track": "full-stack", "weeks": 4})))
    results.append(time_endpoint("GET /api/crs", lambda: client.get("/api/crs", headers=headers)))
    results.append(time_endpoint("POST /api/mentor/next", lambda: client.post("/api/mentor/next", headers=headers, json={})))
    results.append(time_endpoint("GET /api/mentor/weekly-plan", lambda: client.get("/api/mentor/weekly-plan", headers=headers)))
    results.append(time_endpoint("GET /api/mentor/log", lambda: client.get("/api/mentor/log", headers=headers)))

    # Interview cycle timing + RSS during interview
    t_iv0 = time.perf_counter()
    s_res = client.post("/api/interview/start", headers=headers, json={"track": "full-stack", "type": "mixed", "num_questions": 3}).get_json()
    start_ms = round((time.perf_counter() - t_iv0) * 1000.0, 1)

    wav_bytes = (BACKEND_ROOT / "tests" / "fixtures" / "sample_speech.wav").read_bytes()
    t_stt0 = time.perf_counter()
    _ = client.post("/api/interview/transcribe", headers=headers, data={"session_id": s_res["session_id"], "question_id": s_res["question"]["id"], "audio": (io.BytesIO(wav_bytes), "ans.wav")}, content_type="multipart/form-data")
    stt_ms = round((time.perf_counter() - t_stt0) * 1000.0, 1)
    rss_interview = get_rss_mb()

    t_ans0 = time.perf_counter()
    _ = client.post("/api/interview/answer", headers=headers, json={"session_id": s_res["session_id"], "question_id": s_res["question"]["id"], "transcript": "Python and React are used for full stack web apps."})
    ans_ms = round((time.perf_counter() - t_ans0) * 1000.0, 1)

    t_fin0 = time.perf_counter()
    _ = client.post("/api/interview/finish", headers=headers, json={"session_id": s_res["session_id"]})
    fin_ms = round((time.perf_counter() - t_fin0) * 1000.0, 1)

    print(f"Interview: start={start_ms}ms | transcribe(5.6s wav)={stt_ms}ms | answer(judge+next)={ans_ms}ms | finish={fin_ms}ms | RSS_during_interview={rss_interview} MB")

    out_path = REPO_ROOT / "docs" / "results" / "perf_bench.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(
            {
                "rss_boot_mb": rss_boot,
                "rss_all_models_mb": rss_loaded,
                "rss_during_interview_mb": rss_interview,
                "warmup_s": warmup_s,
                "endpoints": results,
                "interview": {"start_ms": start_ms, "transcribe_sample_ms": stt_ms, "answer_ms": ans_ms, "finish_ms": fin_ms},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
