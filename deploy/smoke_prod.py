#!/usr/bin/env python3
"""Production smoke & latency verification script for CareerGPT.

Usage:
  python deploy/smoke_prod.py --base-url https://careergpt.duckdns.org
  python deploy/smoke_prod.py --base-url http://127.0.0.1 --skip-port-check
"""

from __future__ import annotations

import argparse
import json
import socket
import ssl
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid


def _build_minimal_pdf(text: str) -> bytes:
    """Create a valid single-page PDF in memory without external dependencies."""
    safe = text.replace("(", "[").replace(")", "]")
    stream = f"BT /F1 11 Tf 50 750 Td ({safe}) Tj ET".encode("latin-1", "replace")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for o in objs:
        offsets.append(len(out))
        out.extend(o)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def _req(
    base_url: str,
    method: str,
    path: str,
    *,
    token: str | None = None,
    json_body: dict | None = None,
    raw_body: bytes | None = None,
    headers: dict[str, str] | None = None,
    ctx: ssl.SSLContext | None = None,
    timeout: float = 30.0,
) -> tuple[int, dict | str]:
    url = base_url.rstrip("/") + path
    hdrs = dict(headers or {})
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
    data = raw_body
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
            try:
                return resp.status, json.loads(body)
            except Exception:
                return resp.status, body
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, body


def _multipart_resume(pdf_bytes: bytes, target_role_soc: str) -> tuple[bytes, str]:
    boundary = f"----CareerGPTSmoke{uuid.uuid4().hex}"
    parts = [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"target_role_soc\"\r\n\r\n{target_role_soc}\r\n".encode("utf-8"),
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"smoke_resume.pdf\"\r\nContent-Type: application/pdf\r\n\r\n".encode("utf-8")
        + pdf_bytes
        + b"\r\n",
        f"--{boundary}--\r\n".encode("utf-8"),
    ]
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def _percentile(values: list[float], pct: float) -> float:
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round((pct / 100.0) * (len(s) - 1)))))
    return round(s[idx], 1)


def _check_port_closed(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return False
    except OSError:
        return True


def main() -> int:
    parser = argparse.ArgumentParser(description="CareerGPT production smoke test")
    parser.add_argument("--base-url", required=True, help="e.g. https://careergpt.duckdns.org")
    parser.add_argument("--insecure", action="store_true", help="Skip TLS verification for local self-signed certs")
    parser.add_argument("--skip-port-check", action="store_true", help="Skip external 8000/5000 port-closed check")
    args = parser.parse_args()

    ctx = None
    if args.insecure:
        ctx = ssl._create_unverified_context()

    parsed = urllib.parse.urlparse(args.base_url)
    host = parsed.hostname or "127.0.0.1"

    print(f"[1/10] Checking /api/health at {args.base_url} ...")
    code, health = _req(args.base_url, "GET", "/api/health", ctx=ctx)
    assert code == 200 and isinstance(health, dict), f"/api/health failed: {code} {health}"
    print(f"  status={health.get('status')} db={health.get('db')} llm={health.get('llm')}")
    assert health.get("db") == "up", f"DB not up: {health}"

    email = f"smoke_{uuid.uuid4().hex[:10]}@example.com"
    password = f"Sm0ke!{uuid.uuid4().hex[:12]}"
    token = None

    try:
        print("[2/10] Register + Login + Me ...")
        code, reg = _req(
            args.base_url,
            "POST",
            "/api/auth/register",
            json_body={"name": "Smoke User", "email": email, "password": password},
            ctx=ctx,
        )
        assert code in (200, 201), f"register failed: {code} {reg}"
        code, login = _req(
            args.base_url,
            "POST",
            "/api/auth/login",
            json_body={"email": email, "password": password},
            ctx=ctx,
        )
        assert code == 200 and isinstance(login, dict) and login.get("token"), f"login failed: {code}"
        token = login["token"]

        code, me = _req(args.base_url, "GET", "/api/auth/me", token=token, ctx=ctx)
        assert code == 200, f"/api/auth/me failed: {code}"

        print("[3/10] Updating profile + onboarding ...")
        code, prof = _req(
            args.base_url,
            "PUT",
            "/api/profile",
            token=token,
            json_body={
                "cgpa": 8.4,
                "branch": "CSE",
                "backlogs": 0,
                "internships": 1,
                "target_role_soc": "15-1252.00",
                "target_role_title": "Software Developers",
                "consent_camera_mic": True,
                "skills": ["python", "react", "docker", "sql"],
            },
            ctx=ctx,
        )
        assert code == 200, f"profile update failed: {code} {prof}"

        print("[4/10] Resume ATS analysis ...")
        pdf = _build_minimal_pdf(
            "Skills: Python, React, Node.js, Express, MongoDB, SQL, Docker, Git, TypeScript, REST API. "
            "Projects: Built CareerGPT full stack web app with Flask, React, and MongoDB. "
            "Education: B.Tech Computer Science and Engineering, CGPA 8.4."
        )
        body, ctype = _multipart_resume(pdf, "15-1252.00")
        code, res = _req(
            args.base_url,
            "POST",
            "/api/resume/analyze",
            token=token,
            raw_body=body,
            headers={"Content-Type": ctype},
            ctx=ctx,
            timeout=60.0,
        )
        assert code in (200, 201) and isinstance(res, dict), f"resume analyze failed: {code} {res}"
        resume_id = res["resume_id"]
        print(f"  ats_score={res.get('ats_score')} resume_id={resume_id}")

        print("[5/10] Jobs recommend ...")
        code, jobs = _req(
            args.base_url,
            "POST",
            "/api/jobs/recommend",
            token=token,
            json_body={"resume_id": resume_id, "k": 5},
            ctx=ctx,
        )
        assert code == 200 and isinstance(jobs, dict) and len(jobs.get("jobs", [])) > 0, f"jobs failed: {code}"
        print(f"  returned {len(jobs['jobs'])} jobs")

        print("[6/10] Skill gap analyze ...")
        code, sg = _req(
            args.base_url,
            "POST",
            "/api/skillgap/analyze",
            token=token,
            json_body={"resume_id": resume_id, "target": "Full Stack Developer", "weeks": 4},
            ctx=ctx,
        )
        assert code == 200 and isinstance(sg, dict), f"skillgap failed: {code} {sg}"
        print(f"  gap_ratio={sg.get('gap_ratio')}")

        print("[7/10] CRS + Mentor ...")
        code, crs = _req(args.base_url, "GET", "/api/crs", token=token, ctx=ctx)
        assert code == 200 and isinstance(crs, dict), f"crs failed: {code} {crs}"
        code, mentor = _req(args.base_url, "POST", "/api/mentor/next", token=token, json_body={}, ctx=ctx)
        assert code == 200 and isinstance(mentor, dict), f"mentor failed: {code} {mentor}"
        print(f"  crs={crs.get('crs')} mentor_action={mentor.get('action', {}).get('type')}")

        print("[8/10] Socket.IO handshake check ...")
        code, sio = _req(args.base_url, "GET", "/socket.io/?EIO=4&transport=polling", ctx=ctx)
        assert code == 200 and "sid" in str(sio), f"socket.io handshake failed: {code} {sio}"

        print("[9/10] 20-call latency check (/api/health & /api/crs) ...")
        h_times, c_times = [], []
        for _ in range(20):
            t0 = time.perf_counter()
            c1, _ = _req(args.base_url, "GET", "/api/health", ctx=ctx)
            h_times.append((time.perf_counter() - t0) * 1000.0)
            assert c1 == 200

            t1 = time.perf_counter()
            c2, _ = _req(args.base_url, "GET", "/api/crs", token=token, ctx=ctx)
            c_times.append((time.perf_counter() - t1) * 1000.0)
            assert c2 == 200
        print(
            f"  /api/health p50={_percentile(h_times, 50)}ms p95={_percentile(h_times, 95)}ms | "
            f"/api/crs p50={_percentile(c_times, 50)}ms p95={_percentile(c_times, 95)}ms"
        )
    finally:
        if token:
            print("[10/10] Cleaning up smoke user (DELETE /api/me) ...")
            code, _ = _req(args.base_url, "DELETE", "/api/me", token=token, ctx=ctx)
            assert code in (200, 204), f"DELETE /api/me failed: {code}"

    if not args.skip_port_check:
        for port in (8000, 5000):
            closed = _check_port_closed(host, port)
            assert closed, f"SECURITY: port {port} on {host} is reachable externally!"
        print("  Port check OK: 8000 and 5000 are closed externally.")

    print("SMOKE TEST PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
