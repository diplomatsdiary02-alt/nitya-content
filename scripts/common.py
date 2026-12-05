"""Shared helpers: CSV queue, secrets, Telegram, hashing."""
import csv
import hashlib
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COLUMNS = ["id", "platform", "type", "file", "title", "caption", "date", "time_ist",
           "privacy", "ai_generated", "status", "content_hash", "result", "notes"]


def stopped():
    """A file named STOP in the repo root pauses everything."""
    return (ROOT / "STOP").exists()


def secrets():
    raw = os.environ.get("SECRETS_JSON", "{}")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def accounts():
    for p in sorted((ROOT / "accounts").glob("*/account.json")):
        info = json.loads(p.read_text(encoding="utf-8"))
        yield p.parent, info


def read_rows(csv_path):
    with open(csv_path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_rows(csv_path, rows):
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLUMNS})


def content_hash(row):
    """Fingerprint of what the owner approved: file bytes + title + caption + platform + privacy + time."""
    h = hashlib.sha256()
    path = ROOT / row["file"]
    if path.exists():
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
    for k in ("platform", "type", "title", "caption", "date", "time_ist", "privacy", "ai_generated"):
        h.update(("|" + row.get(k, "")).encode("utf-8"))
    return h.hexdigest()[:16]


def tg_call(token, method, payload=None):
    data = urllib.parse.urlencode(payload or {}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=data)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def tg_send(token, chat_id, text, buttons=None):
    payload = {"chat_id": chat_id, "text": text, "disable_web_page_preview": "true"}
    if buttons:
        payload["reply_markup"] = json.dumps({"inline_keyboard": buttons})
    return tg_call(token, "sendMessage", payload)


def log_line(account_dir, row, status, detail):
    p = ROOT / "logs" / "upload_log.csv"
    new = not p.exists()
    with open(p, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["utc_time", "account", "id", "platform", "status", "detail"])
        from datetime import datetime, timezone
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    account_dir.name, row["id"], row["platform"], status, detail])
