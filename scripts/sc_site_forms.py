#!/usr/bin/env python3
"""Smart Chem Pools: forms of the new smartchempools.com (Success Team, ClickUp DM 2kyd9h1f-1094 msg 80140077236437,
29/12: "Smart Chem is live, test the main form and the free guide form").

Live 29/12: "Contact Form (main site form)" (AK0x0Sq7orkwuCG5ejYc) on home, /contact/ and /schedule/ is in the trigger of
the published "Website Form Fill To Pipeline" (card Pool Leads > New Lead, tags, SMS to Steve, task) — fine; but it
redirected to {{custom_values.booking_calendar_link}}, a custom value the account does not have (= page reloads, no
thank-you) → on-form thank-you message; no e-mail alert → one to steve@ after the SMS (same as WP Pools/Bonneville).
"Free Guide Request" (4OZTRDPUfiNjqdnJrGc2) on /free-guide/ → published "Smart Chem Pools – Free Guide Requests" (card in
Pool Leads > Free Guide Requests + e-mail with the PDF attached) — fine; thank-you text now says to check the inbox.
Both phones get the US country picker.

    python3 scripts/sc_site_forms.py [--apply]
    python3 scripts/sc_site_forms.py test --to <inbox>   # ZZ TEST: alert e-mail copy + free guide flow end to end, cleaned up
"""
from __future__ import annotations

import argparse
import json
import time

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency  # noqa: E402
from pp_lead_email import email_step, insert_after, put  # noqa: E402
from wp_site_forms import latest_form  # noqa: E402

LOC = "Ykjw1clNFPkr4izP9Uaq"
MAIN, GUIDE = "AK0x0Sq7orkwuCG5ejYc", "4OZTRDPUfiNjqdnJrGc2"
FLOW = "2e38700a-88f0-4f73-ba9b-3e0bb2716684"  # Website Form Fill To Pipeline
GUIDE_FLOW = "135a123f-6aab-43cb-8ec0-6bba63cf01a3"
GUIDE_STAGE = "29f57ea2-81aa-4f57-9bbc-00a79244421b"
TO = ["steve@smartchempools.com"]  # Business Email custom value
THANKS = {MAIN: "Thank you! We got your request and will reach out shortly. Need help sooner? Call (512) 970-3359.",
          GUIDE: "Thank you! Your free guide is on its way. Check your inbox (and spam folder) in the next few minutes."}
SUBJECT = "🚨 New website lead: {{contact.name}}"
HEAD = "🚨 NEW LEAD FROM YOUR WEBSITE 🚨"
LINES = ["Name: {{contact.name}}", "Phone: {{contact.phone}}", "Email: {{contact.email}}",
         "Address: {{contact.address1}}, {{contact.city}} {{contact.postal_code}}",
         "The card is in Opportunities → Pool Leads → New Lead."]
BDIR = ROOT / "backup" / "smart-chem-pools-llc"


def fix_form(fid: str, fd: dict) -> list[str]:
    done = []
    ph = next(x for x in fd["form"]["fields"] if x["tag"] == "phone")
    if not ph.get("enableCountryPicker"):
        ph["enableCountryPicker"] = True
        done.append("country picker")
    act = fd["form"]["formAction"]
    if str(act.get("actionType")) != "2" or act.get("thankyouText") != THANKS[fid]:
        act.update(actionType="2", thankyouText=THANKS[fid], redirectUrl="", redirect_url="")
        done.append("thank-you message")
    return done


def email(a: Agency, apply: bool) -> None:
    live = a.workflow(LOC, FLOW)
    tpl = live["workflowData"]["templates"]
    if any(s["type"] == "internal_notification" and s["attributes"].get("type") == "email" for s in tpl):
        print("flow: e-mail já existe"); return
    after = next(s for s in tpl if s["type"] == "internal_notification" and s["attributes"].get("type") == "sms")["id"]
    for to in TO:
        st = email_step(SUBJECT, HEAD, LINES, to)
        tpl = insert_after(tpl, after, st)
        after = st["id"]
    print("flow:", [s["name"] for s in sorted(tpl, key=lambda s: s.get("order", 0))])
    if not apply:
        return
    put(a, LOC, FLOW, live, tpl)
    time.sleep(5)
    chk = a.workflow(LOC, FLOW)
    t2 = chk["workflowData"]["templates"]
    ok = len(t2) == len(live["workflowData"]["templates"]) + len(TO) and chk["status"] == live["status"] \
        and chk.get("allowMultiple") == live.get("allowMultiple")
    print(("✓" if ok else "✗ VERIFICAR"), chk["status"], [s["name"] for s in sorted(t2, key=lambda s: s.get("order", 0))])


def delete_recipient(a: Agency, to: str) -> None:
    hits = a.call("POST", SERVICES, "/contacts/search", body={"locationId": LOC, "pageLimit": 20, "query": to})
    for c in hits.get("contacts", []):
        if (c.get("email") or "").lower() == to.lower() and not c.get("tags"):
            a.call("DELETE", SERVICES, f"/contacts/{c['id']}")
            print("deleted recipient contact", c["id"])


def test(a: Agency, to: str) -> None:
    # 1) alert e-mail: ZZ TEST workflow with only that e-mail step (to `to`), so Steve gets nothing
    wf = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": "ZZ TEST - SC site form e-mail", "parentId": None})
    wid = wf.get("id") or wf.get("_id")
    st = dict(email_step(SUBJECT, HEAD, LINES, to), order=0)
    live = a.workflow(LOC, wid)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": live["name"], "version": live.get("version", 1),
           "status": "published", "parentId": None, "allowMultiple": True, "workflowData": {"templates": [st]}})
    plus = to.replace("@", "+scguide@")
    ct = a.call("POST", SERVICES, "/contacts/", body={"locationId": LOC, "firstName": "ZZ TEST", "lastName": "SC Form",
                "email": plus, "address1": "1 Test St", "city": "Burnet", "postalCode": "78611"})
    cid = (ct.get("contact") or ct)["id"]
    time.sleep(3)
    a.call("POST", SERVICES, f"/contacts/{cid}/workflow/{wid}", body={})
    # 2) free guide: the real published flow (card + e-mail with the PDF to the contact = my inbox)
    a.call("POST", SERVICES, f"/contacts/{cid}/workflow/{GUIDE_FLOW}", body={})
    print("test contact", cid, "— waiting 90 s")
    time.sleep(90)
    o = a.call("GET", SERVICES, "/opportunities/search", params={"location_id": LOC, "contact_id": cid})
    opps = o.get("opportunities", [])
    print(("✓" if any(x["pipelineStageId"] == GUIDE_STAGE for x in opps) else "✗"), "card Free Guide Requests",
          [x["pipelineStageId"] for x in opps])
    conv = a.call("GET", SERVICES, "/conversations/search", params={"locationId": LOC, "contactId": cid})
    for c in conv.get("conversations", []):
        ms = a.call("GET", SERVICES, f"/conversations/{c['id']}/messages").get("messages", {})
        for m in (ms.get("messages") if isinstance(ms, dict) else ms) or []:
            print("  msg", m.get("messageType"), m.get("status"), m.get("direction"), (m.get("meta") or {}).get("email", {}).get("subject") if m.get("meta") else "")
    for x in opps:
        a.call("DELETE", SERVICES, f"/opportunities/{x['id']}")
    a.call("DELETE", BACKEND, f"/workflow/{LOC}/{wid}")
    a.call("DELETE", SERVICES, f"/contacts/{cid}")
    time.sleep(5)
    delete_recipient(a, to)
    print("cleanup done")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", default="plan", choices=["plan", "apply", "test"])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--to")
    args = ap.parse_args()
    apply = args.apply or args.mode == "apply"
    a = Agency()
    if args.mode == "test":
        test(a, args.to); return 0
    stamp = time.strftime("%Y%m%d-%H%M%S")
    BDIR.mkdir(parents=True, exist_ok=True)
    if apply:
        (BDIR / f"workflow-{FLOW}-{stamp}.json").write_text(
            json.dumps({"workflow": a.workflow(LOC, FLOW), "triggers": a.triggers(LOC, FLOW)}))
    for fid in (MAIN, GUIDE):
        fm, fd = latest_form(a, fid)
        todo = fix_form(fid, fd)
        print("form", fm["name"], todo or "ok")
        if apply and todo:
            (BDIR / f"form-{fid}-{stamp}.json").write_text(json.dumps(fm))
            a.call("POST", BACKEND, f"/forms/{fid}", body={"name": fm["name"], "formData": fd})
            time.sleep(8)
            _, chk = latest_form(a, fid)
            left = fix_form(fid, json.loads(json.dumps(chk)))
            print(("✓" if not left and len(chk["form"]["fields"]) == len(fd["form"]["fields"]) else "✗ VERIFICAR"),
                  "form salvo", left)
    email(a, apply)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
