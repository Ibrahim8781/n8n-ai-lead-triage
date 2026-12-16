"""Scan exported n8n workflow JSON for secrets before committing.

    python scripts/check_export.py              # scans workflows/*.json
    python scripts/check_export.py some.json    # scans given files

Exit code 0 = nothing found, 1 = something suspicious (do NOT commit).
Findings never print the secret itself, only what kind it is and where.

Replace real values in the export with the placeholder REPLACE_ME.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PATTERNS = {
    "Slack webhook URL": re.compile(r"hooks\.slack\.com/services/(?!REPLACE_ME)[A-Za-z0-9/_-]{10,}"),
    "Groq API key": re.compile(r"gsk_[A-Za-z0-9]{20,}"),
    "Google API key": re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    "OpenAI-style key": re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    "Telegram bot token": re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b"),
    "Bearer token": re.compile(r"Bearer\s+(?!REPLACE_ME)[A-Za-z0-9._~+/=-]{16,}"),
    "Email address": re.compile(r"[A-Za-z0-9._%+-]+@(?!example\.|[a-z0-9-]+\.example\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "Google Sheet ID": re.compile(r"/spreadsheets/d/[A-Za-z0-9_-]{20,}"),
}


def env_secrets():
    """Values from .env, so we also catch the exact secrets you use."""
    found = {}
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                value = value.strip().strip('"').strip("'")
                if len(value) >= 8:
                    found[key.strip()] = value
    return found


def scan(path, secrets):
    text = path.read_text(encoding="utf-8")
    problems = []
    try:
        json.loads(text)
    except ValueError:
        problems.append("file is not valid JSON")
    for label, rx in PATTERNS.items():
        for m in rx.finditer(text):
            line = text.count("\n", 0, m.start()) + 1
            problems.append(f"{label} at line {line}")
    for key, value in secrets.items():
        if value in text:
            problems.append(f"exact value of {key} from .env")
    return problems


def main(argv):
    files = [Path(a) for a in argv] or sorted((ROOT / "workflows").glob("*.json"))
    if not files:
        print("No JSON files to scan.")
        return 0
    secrets = env_secrets()
    bad = False
    for f in files:
        problems = scan(f, secrets)
        if problems:
            bad = True
            print(f"[FOUND] {f}")
            for p in problems:
                print(f"    - {p}")
        else:
            print(f"[clean] {f}")
    if bad:
        print("\nDo NOT commit. Replace those values with REPLACE_ME and re-run.")
        return 1
    print("\nNothing suspicious found. (This is a pattern scan, not a guarantee. Skim the JSON too.)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
