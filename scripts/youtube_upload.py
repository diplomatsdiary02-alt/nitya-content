"""YouTube uploader. Uploads ONLY rows whose status is Approved.

privacy column:
  private    -> upload as private (use this for the first tests)
  scheduled  -> upload private with publishAt = date + time_ist (YouTube publishes it)
  public     -> public right away
Failed uploads are never retried blindly: the row becomes Error and you decide.
"""
import os
import sys
from datetime import datetime, timedelta, timezone

from common import (accounts, content_hash, log_line, read_rows, ROOT, secrets,
                    stopped, tg_send, write_rows)

IST = timezone(timedelta(hours=5, minutes=30))
S = secrets()
TG_TOKEN = S.get("TELEGRAM_BOT_TOKEN", "")
TG_CHAT = str(S.get("TELEGRAM_CHAT_ID", ""))


def notify(text):
    if TG_TOKEN and TG_CHAT:
        try:
            tg_send(TG_TOKEN, TG_CHAT, text)
        except Exception as exc:  # notification must never break the run
            print("telegram notify failed:", exc)


def build_service(prefix):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    cid = S.get(f"{prefix}_YT_CLIENT_ID")
    sec = S.get(f"{prefix}_YT_CLIENT_SECRET")
    ref = S.get(f"{prefix}_YT_REFRESH_TOKEN")
    if not (cid and sec and ref):
        return None
    creds = Credentials(None, refresh_token=ref, client_id=cid, client_secret=sec,
                        token_uri="https://oauth2.googleapis.com/token",
                        scopes=["https://www.googleapis.com/auth/youtube.upload"])
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def publish_at(row):
    dt = datetime.strptime(f"{row['date']} {row['time_ist']}", "%Y-%m-%d %H:%M").replace(tzinfo=IST)
    return dt.astimezone(timezone.utc)


def upload(yt, row):
    from googleapiclient.http import MediaFileUpload
    title = row["title"].strip()
    if row["type"] == "short" and "#shorts" not in title.lower():
        title = (title + " #Shorts")[:100]
    status = {"selfDeclaredMadeForKids": False}
    privacy = row["privacy"] or "private"
    if privacy == "scheduled":
        when = publish_at(row)
        if when <= datetime.now(timezone.utc) + timedelta(minutes=15):
            raise ValueError("scheduled time is in the past; change date/time and approve again")
        status["privacyStatus"] = "private"
        status["publishAt"] = when.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    elif privacy in ("private", "public", "unlisted"):
        status["privacyStatus"] = privacy
    else:
        raise ValueError("privacy must be private, scheduled, public or unlisted")
    if row["ai_generated"].strip().lower() == "true":
        status["containsSyntheticMedia"] = True
    body = {"snippet": {"title": title, "description": row["caption"], "categoryId": "27"},
            "status": status}
    media = MediaFileUpload(str(ROOT / row["file"]), chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return resp["id"]


def main():
    if stopped():
        print("STOP file present; no uploads.")
        return 0
    for acc_dir, info in accounts():
        csv_path = acc_dir / "schedule.csv"
        rows = read_rows(csv_path)
        todo = [r for r in rows if r["platform"] == "youtube" and r["status"] == "Approved"]
        if not todo:
            continue
        yt = build_service(info["key"])
        for row in rows:
            if row not in todo:
                continue
            if yt is None:
                row["status"] = "Error"
                row["result"] = f"YouTube secrets for {info['key']} are missing"
                log_line(acc_dir, row, "error", row["result"])
                continue
            if content_hash(row) != row["content_hash"]:
                row["status"] = "Draft"
                row["result"] = "changed after approval; approve again"
                log_line(acc_dir, row, "blocked", row["result"])
                notify(f"{row['id']}: approval ke baad badlav mila, upload roka. Dobara approval chahiye.")
                continue
            try:
                vid = upload(yt, row)
                row["status"] = "Uploaded"
                row["result"] = f"https://www.youtube.com/watch?v={vid} ({row['privacy'] or 'private'})"
                log_line(acc_dir, row, "uploaded", row["result"])
                notify(f"{row['id']} upload ho gaya: {row['result']}")
            except Exception as exc:
                row["status"] = "Error"
                row["result"] = str(exc)[:300]
                log_line(acc_dir, row, "error", row["result"])
                notify(f"{row['id']} upload fail: {row['result']}")
        write_rows(csv_path, rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
