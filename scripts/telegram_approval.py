"""Approval desk.

1. Rows with status Draft get a preview on Telegram with three buttons.
2. Button presses (read with getUpdates) change the status:
      Approve -> Approved   Changes -> Changes   Reject -> Rejected
3. If anything in a row changed after it was sent, the approval is cancelled
   and the row goes back to Draft (the version rule).
4. "/stop" in the chat creates the STOP file, "/resume" removes it.

Only the owner's chat (TELEGRAM_CHAT_ID) is obeyed.
"""
import os
import sys

from common import (ROOT, accounts, content_hash, read_rows, secrets, stopped,
                    tg_call, tg_send, write_rows)

OFFSET_FILE = ROOT / "state" / "telegram_offset.txt"
S = secrets()
TOKEN = S.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT = str(S.get("TELEGRAM_CHAT_ID") or os.environ.get("TELEGRAM_CHAT_ID", ""))
REPO = os.environ.get("GITHUB_REPOSITORY", "")

CHECKLIST = ("Approve dabane se pehle: poora video sound ke saath dekha? Facts, prices, "
             "naam sahi? Music aur footage ka right hai? AI label lagega? Caption aur CTA sahi?")


def _safe_send(text):
    try:
        tg_send(TOKEN, CHAT, text)
    except Exception as exc:
        print("message skipped:", exc)


def raw_url(path):
    return f"https://raw.githubusercontent.com/{REPO}/main/{path}" if REPO else path


def send_previews():
    sent = 0
    for acc_dir, info in accounts():
        csv_path = acc_dir / "schedule.csv"
        rows = read_rows(csv_path)
        changed = False
        for row in rows:
            if row["status"] != "Draft":
                continue
            if not (ROOT / row["file"]).exists():
                row["status"] = "Error"
                row["result"] = "file not found: " + row["file"]
                changed = True
                continue
            row["content_hash"] = content_hash(row)
            text = (f"[{info['name']}] Naya {row['type']} approval ke liye\n"
                    f"ID: {row['id']}  ({row['platform']})\n"
                    f"Title: {row['title']}\n"
                    f"Caption: {row['caption']}\n"
                    f"Time: {row['date']} {row['time_ist']} IST   Privacy: {row['privacy']}   "
                    f"AI: {row['ai_generated']}\n"
                    f"Video: {raw_url(row['file'])}\n\n{CHECKLIST}")
            buttons = [[{"text": "Approve", "callback_data": f"ok:{row['id']}"},
                        {"text": "Changes", "callback_data": f"chg:{row['id']}"},
                        {"text": "Reject", "callback_data": f"no:{row['id']}"}]]
            tg_send(TOKEN, CHAT, text, buttons)
            row["status"] = "PendingApproval"
            changed = True
            sent += 1
        if changed:
            write_rows(csv_path, rows)
    return sent


def handle_updates():
    offset = 0
    if OFFSET_FILE.exists():
        try:
            offset = int(OFFSET_FILE.read_text().strip())
        except ValueError:
            offset = 0
    resp = tg_call(TOKEN, "getUpdates", {"offset": offset, "timeout": 0,
                                         "allowed_updates": '["callback_query","message"]'})
    updates = resp.get("result", [])
    kinds = ["callback:" + u["callback_query"].get("data", "?") if "callback_query" in u
             else ("message" if "message" in u else "other") for u in updates]
    print(f"getUpdates offset={offset}: {len(updates)} update(s) {kinds}")
    if not updates:
        return 0
    by_id = {}
    for acc_dir, _ in accounts():
        csv_path = acc_dir / "schedule.csv"
        by_id[csv_path] = read_rows(csv_path)
    dirty = set()
    for u in updates:
        offset = max(offset, u["update_id"] + 1)
        if "message" in u:
            m = u["message"]
            text = (m.get("text") or "").strip().lower()
            sender_chat = str(m.get("chat", {}).get("id"))
            if text == "/id":
                # Lets the owner read his own chat id; it only tells the sender his own id.
                try:
                    tg_send(TOKEN, sender_chat, f"Aapki chat id: {sender_chat}")
                except Exception as exc:
                    print("/id reply skipped:", exc)
                continue
            if sender_chat != CHAT:
                continue
            if text == "/stop":
                (ROOT / "STOP").write_text("stopped from Telegram\n")
                _safe_send("STOP laga diya. Koi upload nahi hoga. /resume se wapas chalu.")
            elif text == "/resume":
                (ROOT / "STOP").unlink(missing_ok=True)
                _safe_send("STOP hata diya. Uploads phir se chalu.")
            continue
        cb = u.get("callback_query")
        if not cb:
            continue
        if str(cb.get("message", {}).get("chat", {}).get("id")) != CHAT:
            continue
        action, _, rid = cb["data"].partition(":")
        note = "Not found"
        for csv_path, rows in by_id.items():
            for row in rows:
                if row["id"] != rid or row["status"] != "PendingApproval":
                    continue
                if action == "ok":
                    if content_hash(row) != row["content_hash"]:
                        row["status"] = "Draft"
                        row["result"] = "changed after preview, resend"
                        note = "File ya caption badla, naya preview bhejenge"
                    else:
                        row["status"] = "Approved"
                        row["result"] = "approved on telegram"
                        note = "Approved"
                elif action == "chg":
                    row["status"] = "Changes"
                    row["result"] = "changes asked; edit the row, then set status to Draft"
                    note = "Changes: row badal kar status Draft kar dein"
                elif action == "no":
                    row["status"] = "Rejected"
                    row["result"] = "rejected on telegram"
                    note = "Rejected"
                dirty.add(csv_path)
        # Replies are best effort: an old button press can no longer be answered
        # ("query is too old"), and that must never stop the approval from being saved.
        try:
            tg_call(TOKEN, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": note})
        except Exception as exc:
            print("answerCallbackQuery skipped:", exc)
        try:
            tg_send(TOKEN, CHAT, f"{rid}: {note}")
        except Exception as exc:
            print("confirmation message skipped:", exc)
    for csv_path in dirty:
        write_rows(csv_path, by_id[csv_path])
    OFFSET_FILE.parent.mkdir(exist_ok=True)
    OFFSET_FILE.write_text(str(offset))
    return len(updates)


def main():
    if not TOKEN or not CHAT:
        print("Telegram secrets missing; skipping approval desk.")
        return 0
    # Read button presses first so /stop and old approvals are honoured.
    n = handle_updates()
    if stopped():
        print("STOP file present; no new previews.")
        return 0
    sent = send_previews()
    print(f"updates handled: {n}, previews sent: {sent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
