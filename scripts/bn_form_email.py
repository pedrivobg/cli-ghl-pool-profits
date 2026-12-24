#!/usr/bin/env python3
"""Bonneville Pool Maintenance (Success Team DM 2kyd9h1f-1094 msg 80140076652886, 24/12): site moved to Lovable
(bonnevillepool.com, 25 of 54 sitemap pages embed the CRM "Main Website Form" eV0Jsarv8dTp59rEiZv5). Team asked:
form → pipeline card + notifications to the client.

Found live: "Website Form Fill To Pipeline" (trigger = Main Website Form + 3 other forms) creates the card in
Pool Leads > New Lead, tags, texts Justin and adds a task, but sends NO e-mail. This adds one internal e-mail to
service@bonnevillepool.com (Justin's login and business e-mail) right after the "New Lead SMS" (same format as
wcp_form_email.py). GET + backup first.

    python3 scripts/bn_form_email.py [--apply]
    python3 scripts/bn_form_email.py --test pedro@poolprofits.com   # throwaway flow in this account, sample to `to`
"""
from __future__ import annotations

import argparse
import json
import time
import uuid

from _common import ROOT, load_dotenv
from pp_lead_email import email_step, insert_after, put

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC = "DeSfqW31OleIiU7eUt35"
FLOW = "Website Form Fill To Pipeline"
TO = ["service@bonnevillepool.com"]
SUBJECT = "🚨 New website lead: {{contact.name}}"
HEAD = "🚨 NEW LEAD FROM YOUR WEBSITE 🚨"
LINES = ["Name: {{contact.name}}", "Phone: {{contact.phone}}", "Email: {{contact.email}}",
         "Pool ZIP code: {{contact.postal_code}}", "Service: {{contact.service_requested}}",
         "About the pool: {{contact.pool_details}}",
         "The card is in Opportunities → Pool Leads → New Lead."]


def run_test(a: Agency, to: str) -> int:
    go, done = "zz lead email test go", "zz lead email test done"
    a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": go})
    res = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": "ZZ TEST lead email", "status": "draft"})
    wid = res.get("id") or res.get("_id")
    tag = {"id": str(uuid.uuid4()), "order": 0, "name": "Add Tag", "type": "add_contact_tag",
           "attributes": {"tags": [done], "type": "add_contact_tag"}}
    tpl = insert_after([tag], tag["id"], email_step(SUBJECT, HEAD, LINES, to))
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": "ZZ TEST lead email", "version": 1,
                                                           "status": "published", "workflowData": {"templates": tpl}})
    trig = {"type": "contact_tag", "name": "Contact Tag", "masterType": "highlevel", "schedule_config": {},
            "conditions": [{"operator": "index-of-true", "field": "tagsAdded", "value": go, "title": "Tag Added",
                            "type": "select", "id": "tag-added"}], "workflowId": wid, "workflow_id": wid,
            "location_id": LOC, "actions": [{"workflow_id": wid, "type": "add_to_workflow"}],
            "targetActionId": tpl[0]["id"]}
    t = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=trig)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={**trig, "id": t["id"]})
    time.sleep(5)
    fields = {f.get("fieldKey"): f["id"] for f in a.custom_fields(LOC)}
    c = a.call("POST", SERVICES, "/contacts/upsert", body={
        "locationId": LOC, "firstName": "ZZ TEST", "lastName": "Lead Email", "email": "zz-lead-email-test@example.com",
        "postalCode": "84037", "source": "TEST form",
        "customFields": [{"id": fields["contact.service_requested"], "field_value": "Weekly pool service"},
                         {"id": fields["contact.pool_details"], "field_value": "Test only, please ignore"}]})
    cid = c["contact"]["id"]
    time.sleep(3)
    a.call("POST", SERVICES, f"/contacts/{cid}/tags", body={"tags": [go]})
    time.sleep(30)
    ran = done in a.call("GET", SERVICES, f"/contacts/{cid}")["contact"].get("tags", [])
    print(("ok" if ran else "FALHOU"), "workflow de teste; e-mail para", to)
    a.call("DELETE", SERVICES, f"/contacts/{cid}")
    a.call("DELETE", BACKEND, f"/workflow/{LOC}/{wid}")
    return 0 if ran else 1


def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--apply", action="store_true"); p.add_argument("--test")
    args = p.parse_args()
    load_dotenv(); a = Agency()
    if args.test:
        return run_test(a, args.test)
    w = next(x for x in a.workflows(LOC) if x["name"] == FLOW)
    wid = w.get("id") or w["_id"]
    live = a.workflow(LOC, wid)
    t = live["workflowData"]["templates"]
    if any(s["type"] == "internal_notification" and s["attributes"].get("type") == "email" for s in t):
        print("already has an e-mail alert:", [s["name"] for s in t]); return 0
    bdir = ROOT / "backup" / "bonneville-pool-maintenance"; bdir.mkdir(parents=True, exist_ok=True)
    (bdir / f"{wid}-{time.strftime('%Y%m%d%H%M')}.json").write_text(json.dumps(live, indent=1))
    after = next(s for s in t if s["type"] == "internal_notification" and s["attributes"].get("type") == "sms")["id"]
    for to in TO:
        step = email_step(SUBJECT, HEAD, LINES, to)
        t = insert_after(t, after, step)
        after = step["id"]
    print([(s["order"], s["type"], s["name"]) for s in sorted(t, key=lambda s: s["order"])])
    if not args.apply:
        print("plan only (--apply to write)"); return 0
    put(a, LOC, wid, live, t)
    time.sleep(5)
    chk = a.workflow(LOC, wid)
    print("status", chk["status"], chk.get("allowMultiple"), [(s["name"], s["attributes"].get("email", {}).get("to"))
                                    for s in chk["workflowData"]["templates"] if s["type"] == "internal_notification"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
