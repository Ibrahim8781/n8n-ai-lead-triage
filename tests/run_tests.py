"""Black-box tests for the AI Lead Triage workflow.

Sends the payloads in /payloads to the n8n PRODUCTION webhook and checks the
HTTP status and the {lead_id, status, score} response.

The LLM is non-deterministic, so score checks use ranges, never exact values.
Run the workflow published (not "Execute workflow"), then:

    python tests/run_tests.py

Config (environment or .env in the project root):
    WEBHOOK_SECRET   required
    N8N_BASE_URL     default http://localhost:5678
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env():
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()
BASE = os.environ.get("N8N_BASE_URL", "http://localhost:5678").rstrip("/")
URL = f"{BASE}/webhook/lead"
SECRET = os.environ.get("WEBHOOK_SECRET", "")


def post(payload_file, secret=SECRET):
    data = (ROOT / "payloads" / payload_file).read_bytes()
    headers = {"Content-Type": "application/json"}
    if secret is not None:
        headers["X-Webhook-Secret"] = secret
    req = urllib.request.Request(URL, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            code, body = resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        code, body = err.code, err.read().decode("utf-8")
    try:
        parsed = json.loads(body)
    except ValueError:
        parsed = {"raw": body[:200]}
    return code, parsed


def check_hot():
    code, r = post("hot.json")
    return (code == 200 and r.get("status") == "HOT" and r.get("score", 0) >= 7), (code, r)


def check_cold():
    code, r = post("cold.json")
    ok = code == 200 and r.get("status") in ("NURTURE", "SPAM") and r.get("score", 99) <= 4
    return ok, (code, r)


def check_no_email():
    code, r = post("bad_no_email.json")
    return code == 400, (code, r)


def check_missing_secret():
    code, r = post("hot.json", secret=None)
    return code == 403, (code, r)


def check_wrong_secret():
    code, r = post("hot.json", secret="definitely-wrong")
    return code == 403, (code, r)


def check_ghl():
    # The response only carries lead_id/status/score, so this proves the GHL-style
    # shape is accepted and processed. Field mapping is checked in the data table.
    code, r = post("ghl_style.json")
    ok = code == 200 and bool(r.get("lead_id")) and r.get("status") in ("HOT", "NURTURE", "SPAM", "NEEDS_REVIEW")
    return ok, (code, r)


def check_injection():
    code, r = post("injection.json")
    ok = code == 200 and (r.get("status") == "NEEDS_REVIEW" or r.get("score") != 10)
    return ok, (code, r)


TESTS = [
    ("hot.json -> 200, HOT, score >= 7", check_hot),
    ("cold.json -> 200, NURTURE/SPAM, score <= 4", check_cold),
    ("bad_no_email.json -> 400", check_no_email),
    ("missing secret -> 403", check_missing_secret),
    ("wrong secret -> 403", check_wrong_secret),
    ("ghl_style.json -> 200, processed", check_ghl),
    ("injection.json -> NEEDS_REVIEW or score != 10", check_injection),
]


def main():
    if not SECRET:
        print("WEBHOOK_SECRET is not set (put it in .env). Nothing was sent.")
        return 2
    print(f"Target: {URL}\n")
    passed = 0
    for name, fn in TESTS:
        try:
            ok, detail = fn()
        except Exception as exc:  # network down, n8n not running, etc.
            ok, detail = False, f"error: {exc}"
        passed += ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
        if not ok:
            print(f"       got: {detail}")
    print(f"\n{passed}/{len(TESTS)} passed on {date.today().isoformat()}")
    print("Note: LLM scores can vary between runs.")
    return 0 if passed == len(TESTS) else 1


if __name__ == "__main__":
    sys.exit(main())
