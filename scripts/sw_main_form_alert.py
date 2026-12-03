#!/usr/bin/env python3
"""Sunwave: "Main Website Form → New Lead" (form rmFOzV8B, every page of sunwavepros.com since 1/12) only created the
card, no alert (Chris 2/12: "are they getting notifications?"). Adds the same "New Lead SMS" the other website forms
send (Website Form Fill / Service Quote → David Connolly) right after the card. Backup first; status/re-entry kept.

    python3 scripts/sw_main_form_alert.py            # plan
    python3 scripts/sw_main_form_alert.py --apply
"""
from __future__ import annotations

import argparse
import json
import time
import uuid

from _common import ROOT, load_dotenv
from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

LOC, NAME = "GeeXTPcJXAoVUAmzLxfT", "Main Website Form → New Lead"
USER = "aBXyonAu6hC7r04MyJ1p"   # David Connolly, same as Website Form Fill To Pipeline
BODY = ("\U0001F6A8 NEW LEAD - Website Form\n\nName: {{contact.name}}\nPhone: {{contact.phone}}\n"
        "Email: {{contact.email}}\nCity: {{contact.city}}\n\nSource: Website Form")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    wf = next(w for w in a.workflows(LOC) if w.get("name") == NAME)
    wid = wf.get("id") or wf.get("_id")
    live = a.workflow(LOC, wid)
    steps = live["workflowData"]["templates"]
    if any(s.get("type") == "internal_notification" for s in steps):
        print("= já tem aviso")
        return 0
    last = steps[-1]
    sid = str(uuid.uuid4())
    new = {"id": sid, "order": len(steps), "attributes": {"type": "sms", "sms": {
        "body": BODY, "selectedUser": [USER], "userType": "user", "attachments": []}},
        "name": "New Lead SMS", "type": "internal_notification", "parentKey": last["id"]}
    print(f"+ {NAME} ({live['status']}): 'New Lead SMS' → David Connolly depois de '{last.get('name')}'")
    if not args.apply:
        return 0
    d = ROOT / "backup" / "sunwave-pool-pros"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live, indent=1))
    last["next"] = sid
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": live["name"], "version": live.get("version", 2),
           "status": live["status"], "allowMultiple": live.get("allowMultiple", True),
           "workflowData": {"templates": steps + [new]}})
    time.sleep(4)
    after = a.workflow(LOC, wid)
    st = after["workflowData"]["templates"]
    ok = (any(s.get("type") == "internal_notification" for s in st) and after["status"] == live["status"]
          and st[0].get("next") == sid)
    print(f"   {'ok' if ok else 'DIFERENTE'} (status {after['status']}, re-entry {after.get('allowMultiple')}, "
          f"{len(st)} passos)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
