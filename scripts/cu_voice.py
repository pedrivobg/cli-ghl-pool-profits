#!/usr/bin/env python3
"""ClickUp voice notes / audio attachments → file + English transcript (Pedro 7/12: never tell the team "it won't play").

The MCP chat tools return a voice note as an empty message. The web app's comment search (same session token as
cu_mark_read.py, injected by the proxy) returns the attachment URL, which downloads without login.

  python3 scripts/cu_voice.py <message_id> <channel_or_task_id> [--date <ms>]   # date = message date (from the MCP)
Prints the transcript; audio + transcript saved under $CU_VOICE_DIR (default: /tmp/cu_voice).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from cu_mark_read import WS, call  # noqa: E402


def find(mid: str, root: str, date: str | None) -> dict:
    cur = None
    if date:
        cur = base64.b64encode(json.dumps({"id": mid, "date": date, "limit": 3, "inclusive": True},
                                          separators=(",", ":")).encode()).decode()
    for _ in range(40):
        body = {"filters": {"root_parent_id": root, "limit": 50}, **({"cursor": cur} if cur else {})}
        r = call("POST", f"/comment-service/v3/workspaces/{WS}/comments/search", body)
        for c in r.get("comments", []):
            if c["id"] == mid:
                return c
        cur = r.get("next_cursor")
        if not cur:
            break
    raise SystemExit(f"message {mid} not found under {root}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("message_id")
    ap.add_argument("root", help="chat channel id (e.g. 2kyd9h1f-1134) or task id")
    ap.add_argument("--date", help="message date in ms (makes the lookup one call)")
    ap.add_argument("--model", default="small")
    a = ap.parse_args()
    c = find(a.message_id, a.root, a.date)
    atts = [p["attachment"] for p in c.get("comment", []) if p.get("type") == "attachment"]
    from cu_file import signed  # video/file pasted as a link preview (Frank 9/12): sign it like an attachment
    for p in c.get("comment", []):
        u = (p.get("link_preview") or {}).get("url", "")
        if p.get("type") == "link_preview" and "clickup-attachments.com" in u:
            name = urllib.request.unquote(u.split("?")[0].rsplit("/", 1)[-1])
            atts.append({"title": name, "url": signed(u), "mime_type": "video/mp4" if name.endswith(".mp4") else ""})
    if not atts:
        print("no attachment; text:", c.get("text_content"))
        return 1
    out = os.environ.get("CU_VOICE_DIR", "/tmp/cu_voice")
    os.makedirs(out, exist_ok=True)
    for at in atts:
        path = os.path.join(out, at["title"])
        urllib.request.urlretrieve(at["url"], path)
        print(f"downloaded {path} ({at.get('mime_type')}, {at.get('size')} bytes)")
        if not (at.get("mime_type") or "").startswith(("audio", "video")):
            continue
        raw = path + ".f32"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", path, "-ar", "16000", "-ac", "1", "-f", "f32le", raw],
                       check=True)
        import numpy as np  # pip install faster-whisper (once per container)
        from faster_whisper import WhisperModel
        segs, _ = WhisperModel(a.model, device="cpu", compute_type="int8").transcribe(
            np.fromfile(raw, dtype=np.float32), language="en")
        text = " ".join(s.text.strip() for s in segs)
        open(path + ".txt", "w").write(text)
        print("TRANSCRIPT:", text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
