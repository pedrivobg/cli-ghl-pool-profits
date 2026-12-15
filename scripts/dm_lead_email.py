#!/usr/bin/env python3
"""Damon's Pool Care: website form leads also e-mail the client (Success Team, ClickUp DM 15/12).

The "Service Page Contact Form (main form on site)" (K6fsdVbYIh2vMCcwXhhY) already triggers "Website Form Fill To
Pipeline" (card in Pool Leads > New Lead + SMS to Damon). This adds one internal e-mail to the business inbox right
after the SMS. Backup first; dry-run unless --apply.

  python3 scripts/dm_lead_email.py [--apply]
"""
from __future__ import annotations

import argparse
import json
import time

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import Agency, BACKEND  # noqa: E402
from pp_lead_email import BV_DETAILS, alert_of, email_step, insert_after, put  # noqa: E402

LOC = "kSQdQ60Qv9JFriZwF1jk"
FLOW = "ecbd9678-e151-4ca5-9f31-50563cc176fe"  # Website Form Fill To Pipeline
TO = "info@damonspoolcare.com"  # business e-mail of the account
STEP = ("🚨 New website lead: {{contact.name}}", "🚨 NEW LEAD FROM YOUR WEBSITE 🚨",
        BV_DETAILS + ["New customer: {{contact.are_you_a_new_customer}}",
                      "Service requested: {{contact.service_requested}}", "Form: {{contact.source}}",
                      "The card is in Opportunities → Pool Leads → New Lead."])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    a = Agency()
    live = a.workflow(LOC, FLOW)
    tpl = live["workflowData"]["templates"]
    if any(s["type"] == "internal_notification" and s["attributes"].get("type") == "email"
           and s["attributes"]["email"].get("to") == TO for s in tpl):
        print("já manda e-mail para", TO)
        return 0
    alert = alert_of(tpl)
    new = insert_after(tpl, alert["id"], email_step(*STEP, TO))
    print(f"{live['name']} [{live['status']}]: + e-mail para {TO} depois de '{alert['name']}'")
    if not args.apply:
        return 0
    bdir = ROOT / "backup" / "damons-pool-care"
    bdir.mkdir(parents=True, exist_ok=True)
    trs = a.triggers(LOC, FLOW)
    (bdir / f"workflow-{FLOW}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(
        json.dumps({"workflow": live, "triggers": trs}))
    put(a, LOC, FLOW, live, new)
    time.sleep(5)
    after = a.workflow(LOC, FLOW)
    t2 = after["workflowData"]["templates"]
    ids = {s["id"] for s in t2}
    ok = len(t2) == len(tpl) + 1 and after["status"] == live["status"] and \
        after.get("allowMultiple") == live.get("allowMultiple") and \
        all(r in ids for s in t2 for r in [s.get("parentKey"), s.get("parent")] if r)
    print(("✓" if ok else "✗ VERIFICAR"), after["status"], len(t2), "passos",
          "| re-entry", after.get("allowMultiple"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
