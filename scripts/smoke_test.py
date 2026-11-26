#!/usr/bin/env python3
"""Live smoke test against the running stack (stdlib only).

Uploads synthetic lab reports (text PDF + scanned PNG -> OCR in the Celery worker) and
verifies extracted, normalised and flagged values, insights, sharing and the email-verification
flow through Mailpit.  Usage: python scripts/smoke_test.py [base_url]
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from http.cookiejar import CookieJar
from pathlib import Path

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:20500"
MAILPIT = "http://localhost:20525"
SAMPLES = Path(__file__).resolve().parent.parent / "sample_data"
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))


def call(method: str, path: str, token: str | None = None, body: object = None,
         raw: bytes | None = None, ctype: str | None = None, base: str = BASE):
    headers = {"Accept": "application/json"}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if raw is not None:
        data, headers["Content-Type"] = raw, ctype or "application/octet-stream"
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with opener.open(req, timeout=60) as resp:
            payload = resp.read()
            return resp.status, (json.loads(payload) if payload and resp.headers.get_content_type()
                                 == "application/json" else payload)
    except urllib.error.HTTPError as err:
        payload = err.read()
        try:
            return err.code, json.loads(payload)
        except ValueError:
            return err.code, payload


def multipart(fields: dict[str, str], file_path: Path, ctype: str) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts = [f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
             for k, v in fields.items()]
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
        f"filename=\"{file_path.name}\"\r\nContent-Type: {ctype}\r\n\r\n".encode()
        + file_path.read_bytes() + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def check(cond: bool, msg: str) -> None:
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        sys.exit(1)


def wait_report(token: str, rid: str) -> dict:
    for _ in range(60):
        _, rep = call("GET", f"/api/reports/{rid}/", token)
        if rep["status"] in ("completed", "failed"):
            return rep
        time.sleep(0.5)
    raise SystemExit("report did not finish")


def main() -> None:
    status, health = call("GET", "/api/health/")
    check(status == 200 and health["status"] == "ok", f"health {health}")

    status, login = call("POST", "/api/auth/login/",
                         body={"email": "demo@mediscan.dev", "password": "MediScan-Demo-2026!"})
    check(status == 200, "demo login")
    token = login["access"]

    status, prof = call("POST", "/api/profiles/", token,
                        {"display_name": f"Smoke {uuid.uuid4().hex[:6]}", "sex": "female"})
    check(status == 201, "create profile")

    for sample, ctype in (("meera-2026-02-02.pdf", "application/pdf"),
                          ("meera-2026-02-02-scan.png", "image/png")):
        body, mtype = multipart({"profile": str(prof["id"])}, SAMPLES / sample, ctype)
        t0 = time.perf_counter()
        status, rep = call("POST", "/api/reports/", token, raw=body, ctype=mtype)
        check(status == 202, f"upload {sample} -> 202")
        rep = wait_report(token, rep["id"])
        ms = (time.perf_counter() - t0) * 1000
        check(rep["status"] == "completed", f"{sample} processed via {rep['extraction_method']} "
              f"in {ms:.0f} ms end-to-end ({rep['processing_ms']} ms pipeline)")
        res = {r["biomarker_code"]: r for r in rep["results"]}
        check(len(res) == 7, f"{sample}: 7 tests extracted ({sorted(res)})")
        check(res["hemoglobin"]["flag"] == "low" and res["hemoglobin"]["value"] == "11.2",
              "Hb 11.2 g/dL flagged LOW")
        g = res["glucose_fasting"]
        check(g["flag"] == "high" and g["canonical_unit"] == "mg/dL"
              and abs(g["value_canonical"] - 115.3) < 0.5,
              f"FBS 6.4 mmol/L -> {g['value_canonical']} mg/dL flagged HIGH")
        check(res["creatinine"]["flag"] == "normal", "creatinine umol/L converted, NORMAL")
        check(res["ferritin"]["flag"] == "low" and res["tsh"]["flag"] == "high",
              "ferritin LOW, TSH HIGH")

    rid = rep["id"]
    for lang in ("en", "hi", "es"):
        status, ins = call("GET", f"/api/reports/{rid}/insights/?lang={lang}", token)
        cites = next(iter(ins["explanations"].values()))["citations"]
        check(status == 200 and cites and len(ins["questions"]) >= 3,
              f"insights[{lang}] with {len(cites)} citations, {len(ins['questions'])} questions")

    status, pdf = call("GET", f"/api/reports/{rid}/export/", token)
    check(status == 200 and pdf[:4] == b"%PDF", "PDF export")
    status, share = call("POST", f"/api/reports/{rid}/shares/", token, {"expires_in_hours": 1})
    status, public = call("GET", f"/api/public/shares/{share['token']}/")
    check(status == 200 and public["disclaimer"], "public share link works anonymously")
    call("DELETE", f"/api/shares/{share['id']}/", token)
    status, _ = call("GET", f"/api/public/shares/{share['token']}/")
    check(status == 404, "revoked share link returns 404")

    email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
    status, _ = call("POST", "/api/auth/register/", body={"email": email,
                                                          "password": "Sm0ke-Test-pass!"})
    check(status == 201, "register")
    time.sleep(1)
    _, msgs = call("GET", f"/api/v1/search?query=to:{email}", base=MAILPIT)
    msg_id = msgs["messages"][0]["ID"]
    _, msg = call("GET", f"/api/v1/message/{msg_id}", base=MAILPIT)
    key = re.search(r"/verify-email/(\S+)", msg["Text"]).group(1)
    status, _ = call("POST", "/api/auth/verify-email/", body={"key": key})
    check(status == 200, "email verified via link delivered to Mailpit")
    status, new_login = call("POST", "/api/auth/login/", body={"email": email,
                                                               "password": "Sm0ke-Test-pass!"})
    check(status == 200, "new user can log in after verification")
    new_token = new_login["access"]
    status, _ = call("GET", f"/api/reports/{rid}/", new_token)
    check(status == 404, "another account cannot read the demo user's report (no IDOR)")
    status, _ = call("DELETE", "/api/account/", new_token,
                     {"password": "Sm0ke-Test-pass!", "confirm": "DELETE"})
    status2, _ = call("POST", "/api/auth/login/", body={"email": email,
                                                        "password": "Sm0ke-Test-pass!"})
    check(status == 204 and status2 == 401, "account deletion erases the account")

    status, profiles = call("GET", "/api/profiles/", token)
    alex = next(p for p in profiles if p["display_name"].startswith("Alex"))
    status, trends = call("GET", f"/api/profiles/{alex['id']}/trends/", token)
    ldl = next(b for b in trends["biomarkers"] if b["code"] == "ldl")
    check(status == 200 and [p["value"] for p in ldl["points"]] == [142, 128, 112],
          f"trends: LDL {[p['value'] for p in ldl['points']]} mg/dL, change {ldl['change_pct']}%")
    status, export = call("GET", "/api/account/", token)
    n_reports = sum(len(p["reports"]) for p in export["profiles"])
    check(status == 200 and n_reports >= 8, f"JSON export contains {n_reports} reports")
    status, _ = call("GET", "/api/admin/audit-logs/", token)
    check(status == 403, "member cannot read the admin audit log (RBAC)")
    _, admin = call("POST", "/api/auth/login/", body={"email": "admin@mediscan.dev",
                                                      "password": "MediScan-Admin-2026!"})
    status, logs = call("GET", "/api/admin/audit-logs/?action=report.upload", admin["access"])
    check(status == 200 and logs["count"] >= 2, f"admin audit log: {logs['count']} uploads")
    codes = [call("POST", "/api/auth/login/", body={"email": "nobody@example.com",
                                                    "password": "x"})[0] for _ in range(25)]
    check(429 in codes, f"login rate limit kicks in (first 429 at attempt {codes.index(429) + 1})")
    call("DELETE", f"/api/profiles/{prof['id']}/", token)
    print("SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
