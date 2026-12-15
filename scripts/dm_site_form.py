#!/usr/bin/env python3
"""Damon's Pool Care: site form ready for A2P + text to the lead (Success Team, ClickUp DM 2kyd9h1f-1094, 15/12).

The "Service Page Contact Form (main form on site)" (K6fsdVbYIh2vMCcwXhhY, embedded on damonspoolcare.com by the
Success Team 15/12) had the stock consent ("terms & conditions" → example.com, no business name, no STOP/HELP) and
no country picker. The "Website Form Fill To Pipeline" flow only alerted Damon: the lead got no text.

  1. form: consent names the business, rates/frequency/STOP/HELP, links to /privacy-policy/ and /terms-of-use/ of the
     site; phone with the US country picker. Everything else of the form untouched (read from the newest version file).
  2. flow: SMS to the lead right after the "New Lead SMS" alert to Damon (before the existing Wait, so contacts already
     waiting in the flow never get it).

Backup first; dry-run unless --apply.   python3 scripts/dm_site_form.py [--apply]
"""
from __future__ import annotations

import argparse
import json
import time
import uuid

import requests

from _common import ROOT, keep_redirect, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, Agency  # noqa: E402
from pp_lead_email import insert_after, put  # noqa: E402

LOC = "kSQdQ60Qv9JFriZwF1jk"
FORM = "K6fsdVbYIh2vMCcwXhhY"
FLOW = "ecbd9678-e151-4ca5-9f31-50563cc176fe"  # Website Form Fill To Pipeline
SITE = "https://damonspoolcare.com"
PHONE = "(980) 998-3777"
LINK = 'style="color: #FFEA48FF; text-decoration: underline;" target="_blank" rel="noopener"'
CONSENT = ("By checking this box, I agree to receive text messages from Damon's Pool Care about my request, "
           "appointments and services. Message frequency varies. Msg &amp; data rates may apply. Reply STOP to opt "
           "out, HELP for help. See our <a {l} href=\"" + SITE + "/privacy-policy/\">Privacy Policy</a> and "
           "<a {l} href=\"" + SITE + "/terms-of-use/\">Terms of Use</a>.")
SMS = ("Hi {{contact.first_name}}, thanks for contacting Damon's Pool Care! We got your request and will reach out "
       "shortly. Need help sooner? Call us at " + PHONE + ". Reply STOP to opt out.")
BDIR = ROOT / "backup" / "damons-pool-care"


def latest_form(a: Agency) -> tuple[dict, dict]:
    res = a.call("GET", BACKEND, f"/forms/{FORM}")
    fm = res.get("form", res)
    vh = sorted(fm.get("versionHistory") or [], key=lambda v: v.get("updatedAt", ""))
    fd = fm["formData"]
    if vh and vh[-1].get("formDataDownloadUrl"):
        fd = requests.get(vh[-1]["formDataDownloadUrl"], timeout=30).json()
    return fm, fd


def fix_form(fd: dict) -> bool:
    by = {x["tag"]: x for x in fd["form"]["fields"]}
    c, p = by["terms_and_conditions"], by["phone"]
    if "/privacy-policy/" in c.get("placeholder", "") and p.get("enableCountryPicker"):
        return False
    c["placeholder"] = CONSENT.format(l=LINK)
    c["preview"] = f'<span style="color: #F9F9F9FF;">{CONSENT.format(l=LINK)}</span>'
    c["label"] = "SMS consent"
    p["enableCountryPicker"] = True
    fs = fd["form"]["fields"]  # consent right above the button (A2P: shown before submit)
    fs.remove(c)
    fs.insert(next(i for i, x in enumerate(fs) if x["tag"] == "button"), c)
    keep_redirect(fd)
    return True


def sms_step() -> dict:
    return {"id": str(uuid.uuid4()), "name": "SMS - Thanks for your request", "type": "sms",
            "attributes": {"body": SMS, "attachments": []}, "advanceCanvasMeta": {"isDisabled": False}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    a = Agency()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    BDIR.mkdir(parents=True, exist_ok=True)

    fm, fd = latest_form(a)
    if fix_form(fd):
        print("form: consent + links + country picker")
        if args.apply:
            (BDIR / f"form-{FORM}-{stamp}.json").write_text(json.dumps(fm))
            a.call("POST", BACKEND, f"/forms/{FORM}", body={"name": fm["name"], "formData": fd})
            time.sleep(8)
            _, after = latest_form(a)
            ok = "/terms-of-use/" in json.dumps(after) and len(after["form"]["fields"]) == len(fd["form"]["fields"])
            print(("✓" if ok else "✗ VERIFICAR"), "form salvo")
    else:
        print("form: já ok")

    live = a.workflow(LOC, FLOW)
    tpl = live["workflowData"]["templates"]
    if any(s["type"] == "sms" for s in tpl):
        print("flow: já tem SMS ao lead")
        return 0
    alert = next(s for s in tpl if s["type"] == "internal_notification" and s["attributes"].get("type") == "sms")
    new = insert_after(tpl, alert["id"], sms_step())
    print(f"flow {live['name']} [{live['status']}]: + SMS ao lead depois de '{alert['name']}'")
    if not args.apply:
        return 0
    (BDIR / f"workflow-{FLOW}-{stamp}.json").write_text(
        json.dumps({"workflow": live, "triggers": a.triggers(LOC, FLOW)}))
    put(a, LOC, FLOW, live, new)
    time.sleep(5)
    after = a.workflow(LOC, FLOW)
    t2 = after["workflowData"]["templates"]
    ids = {s["id"] for s in t2}
    ok = len(t2) == len(tpl) + 1 and after["status"] == live["status"] and \
        after.get("allowMultiple") == live.get("allowMultiple") and \
        all(r in ids for s in t2 for r in [s.get("parentKey"), s.get("parent")] if r)
    print(("✓" if ok else "✗ VERIFICAR"), after["status"], len(t2), "passos")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
