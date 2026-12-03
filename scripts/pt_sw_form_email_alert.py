#!/usr/bin/env python3
"""Pool Time + Sunwave: main website form workflows only text the owner (Chris 3/12: "are all three getting text AND
email?"). Adds an internal e-mail to the same user right after the "New Lead SMS", same shape as Clean Co's
"Website Form Fill To Pipeline" (which already sends SMS + email + app). Backup first; status/re-entry kept.
Waiting on Pedro's OK ([Aprovar] 3/12) before --apply.

    python3 scripts/pt_sw_form_email_alert.py            # plan
    python3 scripts/pt_sw_form_email_alert.py --apply
"""
from __future__ import annotations

import argparse
import json
import time
import uuid

from _common import ROOT, load_dotenv
from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

TARGETS = [("Ue1ELGKBmfCpt5dyLGoy", "pool-time", "Website Form Fill To Pipeline", "Pool Time"),
           ("GeeXTPcJXAoVUAmzLxfT", "sunwave-pool-pros", "Main Website Form → New Lead", "Sunwave Pool Pros")]
HTML = ("<p style=\"margin:0px;\">\U0001F6A8 NEW LEAD - Website Form<br><br>Name: {{contact.name}}<br>"
        "Phone: {{contact.phone}}<br>Email: {{contact.email}}<br>City: {{contact.city}}<br><br>Source: Website Form</p>")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    rc = 0
    for loc, slug, name, company in TARGETS:
        wf = next(w for w in a.workflows(loc) if w.get("name") == name)
        wid = wf.get("id") or wf.get("_id")
        live = a.workflow(loc, wid)
        steps = live["workflowData"]["templates"]
        if any(s.get("type") == "internal_notification" and (s.get("attributes") or {}).get("type") == "email"
               for s in steps):
            print(f"= {company}: já tem e-mail")
            continue
        sms = next(s for s in steps if s.get("type") == "internal_notification"
                   and (s.get("attributes") or {}).get("type") == "sms")
        user = sms["attributes"]["sms"]["selectedUser"]
        sid = str(uuid.uuid4())
        new = {"id": sid, "name": "New Lead Email", "type": "internal_notification", "parentKey": sms["id"],
               "attributes": {"type": "email", "email": {
                   "isCloned": False, "html": HTML, "selectedUser": user, "userType": "user",
                   "subject": f"\U0001F6A8 New Lead For {company} \U0001F6A8", "attachments": [],
                   "from_name": company}}}
        if sms.get("next"):
            new["next"] = sms["next"]
        print(f"+ {company} / {name} ({live['status']}): 'New Lead Email' → {user} depois de '{sms.get('name')}'")
        if not args.apply:
            continue
        d = ROOT / "backup" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live, indent=1))
        nxt = sms.get("next")
        for s in steps:
            if nxt and s["id"] == nxt:
                s["parentKey"] = sid
        sms["next"] = sid
        out = []
        for s in steps:
            out.append(s)
            if s["id"] == sms["id"]:
                out.append(new)
        for i, s in enumerate(out):
            s["order"] = i
        a.call("PUT", BACKEND, f"/workflow/{loc}/{wid}", body={"name": live["name"],
               "version": live.get("version", 2), "status": live["status"],
               "allowMultiple": live.get("allowMultiple", True), "workflowData": {"templates": out}})
        time.sleep(5)
        after = a.workflow(loc, wid)
        st = after["workflowData"]["templates"]
        ids = {s["id"]: s for s in st}
        chain, cur = [], st[0]
        while cur:
            chain.append(cur.get("name"))
            cur = ids.get(cur.get("next"))
        ok = "New Lead Email" in chain and after["status"] == live["status"] and len(chain) == len(st)
        print(f"   {'ok' if ok else 'DIFERENTE'} (status {after['status']}, re-entry {after.get('allowMultiple')}): "
              + " → ".join(chain))
        rc |= 0 if ok else 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
