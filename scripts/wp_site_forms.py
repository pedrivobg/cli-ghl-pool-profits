#!/usr/bin/env python3
"""WP Pools Ponds and Spas: the 2 site forms → card + alerts (Success Team, ClickUp DM 2kyd9h1f-1094 msg 80140076382784,
task 1k5hqkfj3y1, 22/12).

Forms embedded by the Success Team on the new wppools.com (Kinsta): "WP Pools - Home Page Pool Service Quote Form"
(2N31lavALe9fO3AWHMxw, home + /contact/) and "WP Pools - Service Page Pool Service Request Form" (R77p4K7n7ixnTc7y6GHC,
service pages). Found live 23/12:
  - no workflow listened to them (no card, no alert; the only submissions were team tests);
  - "Are You A New Customer?" pointed to custom field DUgpS9MwxrFfa0fvQvwk, which does not exist in the account
    (answer lost) → field created in the account and both forms repointed;
  - redirect to {{custom_values.booking_calendar_link}}, a custom value the account does not have, and no redirect_url
    (= page reloads) → on-form thank-you message;
  - consent linked the staging site (kinsta.cloud) and did not name the business → business name, STOP/HELP, link to
    wppools.com/privacy-policy/ (the site has no terms page); phone with the US country picker.
Workflow "Website Form Fill To Pipeline" (published; card in Pool Leads > New Lead, tags, SMS to Tiffany, task): both
forms join its trigger, and one e-mail to the business e-mail (Tiffany) goes right after the SMS.

    python3 scripts/wp_site_forms.py [--apply]
    python3 scripts/wp_site_forms.py test --to pedro@poolprofits.com   # ZZ TEST copy of the e-mail, cleaned up after
"""
from __future__ import annotations

import argparse
import json
import time

import requests

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency  # noqa: E402
from pp_lead_email import email_step, insert_after, put  # noqa: E402

LOC = "76DHw4YX0Tycmqcu1Ddb"
FORMS = ["2N31lavALe9fO3AWHMxw", "R77p4K7n7ixnTc7y6GHC"]
FLOW = "c3046679-2a86-4618-9400-b67961da2116"  # Website Form Fill To Pipeline
OLD_FIELD = "DUgpS9MwxrFfa0fvQvwk"
FIELD_NAME = "Are You A New Customer?"
OPTIONS = ["Yes", "No"]
TO = ["tiffany.wpretail@gmail.com"]  # Business Email custom value = location e-mail
PRIVACY = "https://wppools.com/privacy-policy/"
CONSENT = ("By checking this box, I agree to receive text messages from WP Pools Ponds and Spas about my request, "
           "appointments and services. Message frequency varies. Msg &amp; data rates may apply. Reply STOP to opt out, "
           f"HELP for help. See our <a target=\"_blank\" rel=\"noopener\" href=\"{PRIVACY}\">Privacy Policy</a>.")
THANKS = "Thank you! We got your request and will reach out shortly. Need help sooner? Call (616) 522-2477."
SUBJECT = "🚨 New website lead: {{contact.name}}"
HEAD = "🚨 NEW LEAD FROM YOUR WEBSITE 🚨"
BDIR = ROOT / "backup" / "wp-pools-ponds-and-spas"


def lines(key: str) -> list[str]:
    return ["Name: {{contact.name}}", "Phone: {{contact.phone}}", "Email: {{contact.email}}",
            "New customer? {{contact.%s}}" % key.removeprefix("contact."),
            "The card is in Opportunities → Pool Leads → New Lead."]


def latest_form(a: Agency, fid: str) -> tuple[dict, dict]:
    res = a.call("GET", BACKEND, f"/forms/{fid}")
    fm = res.get("form", res)
    vh = sorted(fm.get("versionHistory") or [], key=lambda v: v.get("updatedAt", ""))
    fd = fm["formData"]
    if vh and vh[-1].get("formDataDownloadUrl"):
        fd = requests.get(vh[-1]["formDataDownloadUrl"], timeout=30).json()
    return fm, fd


def field(a: Agency, apply: bool) -> dict | None:
    cfs = a.call("GET", SERVICES, f"/locations/{LOC}/customFields").get("customFields", [])
    cf = next((c for c in cfs if c["name"].strip().lower() == FIELD_NAME.lower()), None)
    if cf or not apply:
        print("field:", cf and (cf["id"], cf.get("fieldKey")) or "cria")
        return cf
    res = a.call("POST", SERVICES, f"/locations/{LOC}/customFields",
                 body={"name": FIELD_NAME, "dataType": "SINGLE_OPTIONS", "options": OPTIONS, "placeholder": "Yes or No?",
                       "position": 0, "model": "contact"})
    cf = res.get("customField") or res
    print("✓ field", cf["id"], cf.get("fieldKey"))
    return cf


def fix_form(fd: dict, cf: dict | None) -> list[str]:
    done = []
    fs = fd["form"]["fields"]
    nc = next((x for x in fs if x.get("tag") in (OLD_FIELD, cf and cf["id"])), None)
    if cf and nc and nc["tag"] != cf["id"]:
        nc.update(id=cf["id"], tag=cf["id"], fieldKey=cf["fieldKey"], picklistOptions=OPTIONS,
                  hiddenFieldQueryKey=cf["fieldKey"].removeprefix("contact."))
        done.append("new-customer field")
    tc = next(x for x in fs if x["tag"] == "terms_and_conditions")
    if PRIVACY not in tc.get("placeholder", ""):
        tc["placeholder"] = f"<p>{CONSENT}</p>"
        if "preview" in tc:
            tc["preview"] = f"<p>{CONSENT}</p>"
        done.append("consent")
    ph = next(x for x in fs if x["tag"] == "phone")
    if not ph.get("enableCountryPicker"):
        ph["enableCountryPicker"] = True
        done.append("country picker")
    act = fd["form"]["formAction"]
    if str(act.get("actionType")) != "2":
        act.update(actionType="2", thankyouText=THANKS, redirectUrl="", redirect_url="")
        done.append("thank-you message")
    return done


def trigger(a: Agency, apply: bool) -> None:
    t = next(t for t in a.triggers(LOC, FLOW) if not t.get("deleted") and t.get("type") == "form_submission")
    c = next(c for c in t["conditions"] if c.get("field") == "form.id")
    miss = [f for f in FORMS if f not in c["value"]]
    print("trigger forms:", c["value"], "+", miss)
    if not (apply and miss):
        return
    c["value"] = [*c["value"], *miss]
    body = {k: t[k] for k in ("type", "name", "masterType", "conditions", "targetActionId") if k in t}
    a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={
        **body, "schedule_config": {}, "id": t["id"], "workflowId": FLOW, "workflow_id": FLOW, "location_id": LOC,
        "actions": [{"workflow_id": FLOW, "type": "add_to_workflow"}]})
    time.sleep(3)
    got = next(x for x in a.triggers(LOC, FLOW) if x["id"] == t["id"])
    v = next(c for c in got["conditions"] if c.get("field") == "form.id")["value"]
    print(("✓" if all(f in v for f in FORMS) else "✗ VERIFICAR"), "trigger", v, got.get("active"))


def email(a: Agency, cf: dict | None, apply: bool) -> None:
    live = a.workflow(LOC, FLOW)
    tpl = live["workflowData"]["templates"]
    if any(s["type"] == "internal_notification" and s["attributes"].get("type") == "email" for s in tpl):
        print("flow: e-mail já existe"); return
    key = cf["fieldKey"] if cf else "contact.are_you_a_new_customer"
    after = next(s for s in tpl if s["type"] == "internal_notification" and s["attributes"].get("type") == "sms")["id"]
    for to in TO:
        st = email_step(SUBJECT, HEAD, lines(key), to)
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


def test(a: Agency, to: str) -> None:
    """ZZ TEST draft-free copy: a published workflow with only the same e-mail (to `to`), a ZZ TEST contact through it,
    then everything deleted (workflow, test contact, and the contact the e-mail step creates for `to`)."""
    cfs = a.call("GET", SERVICES, f"/locations/{LOC}/customFields").get("customFields", [])
    cf = next(c for c in cfs if c["name"] == FIELD_NAME)
    wf = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": "ZZ TEST - WP site form e-mail", "parentId": None})
    wid = wf.get("id") or wf.get("_id")
    st = dict(email_step(SUBJECT, HEAD, lines(cf["fieldKey"]), to), order=0)
    live = a.workflow(LOC, wid)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": live["name"], "version": live.get("version", 1),
           "status": "published", "parentId": None, "allowMultiple": True, "workflowData": {"templates": [st]}})
    ct = a.call("POST", SERVICES, "/contacts/", body={"locationId": LOC, "firstName": "ZZ TEST", "lastName": "WP Form",
                "email": "zztest.wpform@example.com", "customFields": [{"id": cf["id"], "field_value": "Yes"}]})
    cid = (ct.get("contact") or ct)["id"]
    time.sleep(3)
    a.call("POST", SERVICES, f"/contacts/{cid}/workflow/{wid}", body={})
    print("test contact", cid, "in", wid, "— waiting 60 s")
    time.sleep(60)
    a.call("DELETE", BACKEND, f"/workflow/{LOC}/{wid}")
    a.call("DELETE", SERVICES, f"/contacts/{cid}")
    time.sleep(5)
    hits = a.call("POST", SERVICES, "/contacts/search", body={"locationId": LOC, "pageLimit": 20, "query": to})
    for c in hits.get("contacts", []):
        if (c.get("email") or "").lower() == to.lower() and not c.get("tags"):
            a.call("DELETE", SERVICES, f"/contacts/{c['id']}")
            print("deleted recipient contact", c["id"])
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
    cf = field(a, apply)
    for fid in FORMS:
        fm, fd = latest_form(a, fid)
        todo = fix_form(fd, cf)
        print("form", fm["name"], todo or "ok")
        if apply and todo:
            (BDIR / f"form-{fid}-{stamp}.json").write_text(json.dumps(fm))
            a.call("POST", BACKEND, f"/forms/{fid}", body={"name": fm["name"], "formData": fd})
            time.sleep(8)
            _, chk = latest_form(a, fid)
            left = fix_form(json.loads(json.dumps(chk)), cf)
            print(("✓" if not left and len(chk["form"]["fields"]) == len(fd["form"]["fields"]) else "✗ VERIFICAR"),
                  "form salvo", left)
    trigger(a, apply)
    email(a, cf, apply)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
