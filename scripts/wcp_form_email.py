#!/usr/bin/env python3
"""West Coast Pool Care (Success Team, ClickUp DM 2kyd9h1f-1094 msg 80140075754978, 20/12): the site's "Main Website
Form" (1GLzvZb1i4SIPDLzgyER, embedded on westcoastpoolcare.com) must e-mail the client on every new lead.

Found live: form emailNotifications false; "Website Form Fill To Pipeline" (trigger = Main Website Form + 3 other
website forms) only texts Milen. This adds one internal e-mail per address right after the "New Lead SMS"
(same format as pp_lead_email.py): Milen (Business Profile rep, westcoastchemicalco@gmail.com) and the business
e-mail abe@westcoastpoolcare.com. GET + backup first.

    python3 scripts/wcp_form_email.py [--apply]
"""
from __future__ import annotations

import argparse
import json

from _common import ROOT, load_dotenv
from pp_lead_email import email_step, insert_after, put

from cli_anything.gohighlevel.utils.agency import Agency

LOC = "63COocPIEK6XLvRikVK9"
FLOW = "Website Form Fill To Pipeline"
TO = ["westcoastchemicalco@gmail.com", "abe@westcoastpoolcare.com"]
SUBJECT = "🚨 New website lead: {{contact.name}}"
HEAD = "🚨 NEW LEAD FROM YOUR WEBSITE 🚨"
LINES = ["Name: {{contact.name}}", "Phone: {{contact.phone}}", "Email: {{contact.email}}",
         "Pool ZIP code: {{contact.postal_code}}", "Service: {{contact.contactservice_requested}}",
         "About the pool: {{contact.contactpool_details}}",
         "The card is in Opportunities → Pool Leads → New Lead."]


def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--apply", action="store_true"); args = p.parse_args()
    load_dotenv(); a = Agency()
    w = next(x for x in a.workflows(LOC) if x["name"] == FLOW)
    wid = w.get("id") or w["_id"]
    live = a.workflow(LOC, wid)
    t = live["workflowData"]["templates"]
    if any(s["type"] == "internal_notification" and s["attributes"].get("type") == "email" for s in t):
        print("already has an e-mail alert:", [s["name"] for s in t]); return 0
    bdir = ROOT / "backup" / "west-coast-pool-care"; bdir.mkdir(parents=True, exist_ok=True)
    (bdir / f"{wid}.json").write_text(json.dumps(live, indent=1))
    after = next(s for s in t if s["type"] == "internal_notification" and s["attributes"].get("type") == "sms")["id"]
    for to in TO:
        step = email_step(SUBJECT, HEAD, LINES, to)
        t = insert_after(t, after, step)
        after = step["id"]
    print([(s["order"], s["type"], s["name"]) for s in sorted(t, key=lambda s: s["order"])])
    if not args.apply:
        print("plan only (--apply to write)"); return 0
    put(a, LOC, wid, live, t)
    chk = a.workflow(LOC, wid)
    print("status", chk["status"], [(s["name"], s["attributes"].get("email", {}).get("to"))
                                    for s in chk["workflowData"]["templates"] if s["type"] == "internal_notification"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
