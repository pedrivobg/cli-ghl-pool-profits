#!/usr/bin/env python3
"""Cleverblu: endpoint for the website's instant quote calculator (Nomar 26/11, Basecamp upload 10550875653).

    python3 scripts/cb_instant_quote.py plan
    python3 scripts/cb_instant_quote.py test --to pedro@poolprofits.com   # alerts by e-mail to the tester, 3 POSTs, cleanup
    python3 scripts/cb_instant_quote.py live                               # alerts to Nomar (SMS) + info@cleverblu.com

The calculator (single HTML file, setting `submitUrl`) POSTs flat JSON from the browser (CORS on the GHL hook is open):
    source, leadType (Residential weekly service | Outside weekly route | Commercial), poolType, poolSize, plan,
    attachedSpa, heavyTreeDebris, quotedMonthly, trial, propertyName, role, poolsAndSpas, firstName, lastName, phone,
    email, street, city, zip, preferredStart, accessNotes, message, agreedToTerms, smsConsent, submittedAt
Workflow "Website Instant Quote - New Lead" (inbound webhook): contact (name, phone, e-mail, street, city, ZIP) →
custom fields Instant Quote Type / Price / Details → tags new lead + instant quote → card in Pool Leads / New Lead
(source "Website Instant Quote", value = quoted monthly price) → SMS to Nomar + e-mail to info@cleverblu.com (same
inbox as the website form alert) + task → tag by lead type (residential / outside route / commercial).
GET + backup before updating; the existing website form flow is not touched.
"""
from __future__ import annotations

import argparse
import json
import time

import requests

from _common import ROOT, load_dotenv
from bw_forms import build, nid  # noqa: F401  (same tree → GHL template builder, tested on Bluewater)

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC = "Sk6BacCVS1fHPfcuAmOU"           # Cleverblu llc
NOMAR = "8C3wzTzW0YQPKEB7Thhf"
PIPELINE = "PTF7SUBrdCq3r0QFoi1k"      # Pool Leads
NEW_LEAD = "b0e87f11-0ed7-4be5-8955-a1978c1587a2"
INBOX = "info@cleverblu.com"
NAME = "Website Instant Quote - New Lead"
HOOK = "https://services.leadconnectorhq.com/hooks/{loc}/webhook-trigger/{tid}"
W = "{{inboundWebhookRequest.%s}}"
FIELDS = {"Instant Quote Type": "TEXT", "Instant Quote Price": "TEXT", "Instant Quote Details": "LARGE_TEXT"}
TAGS = ["new lead", "instant quote", "instant quote - residential", "instant quote - outside route",
        "instant quote - commercial"]
P = '<p style="margin:0px;font-family:verdana,geneva,sans-serif;font-size:16px;">{}</p>'

DETAILS = ("Property type: " + W % "propertyType" + " · Needs: " + W % "serviceNeeded" + "\n"
           + "Pool: " + W % "poolType" + " · " + W % "poolSize" + " · Plan: " + W % "plan"
           + " · Spa: " + W % "attachedSpa" + " · Heavy trees: " + W % "heavyTreeDebris"
           + "\nPreferred start: " + W % "preferredStart" + " · Access: " + W % "accessNotes"
           + "\nProperty: " + W % "propertyName" + " · Role: " + W % "role" + " · Pools/spas: " + W % "poolsAndSpas"
           + "\nMessage: " + W % "message" + "\nSMS consent: " + W % "smsConsent" + " · Terms: " + W % "agreedToTerms")


def contact() -> dict:
    std = [("firstName", "firstName", "First Name"), ("lastName", "lastName", "Last Name"), ("email", "email", "Email"),
           ("phone", "phone", "Phone"), ("address1", "street", "Street Address"), ("city", "city", "City"),
           ("postalCode", "zip", "Postal Code")]
    return {"name": "Create / update contact", "type": "create_update_contact", "attributes": {
        "type": "create_update_contact",
        "fields": [{"field": f, "value": W % k, "title": t, "type": "text"} for f, k, t in std]}}


def set_fields(cf: dict) -> dict:
    pairs = {"Instant Quote Type": W % "leadType", "Instant Quote Price": W % "quotedMonthly",
             "Instant Quote Details": DETAILS}
    return {"name": "Save quote", "type": "update_contact_field", "attributes": {
        "type": "update_contact_field", "actionType": "update_field_data",
        "fields": [{"field": cf[n], "value": v, "title": n, "type": "text", "date": ""} for n, v in pairs.items()]}}


def tag(*tags: str) -> dict:
    return {"name": "Add Tag " + ", ".join(tags), "type": "add_contact_tag",
            "attributes": {"tags": list(tags), "type": "add_contact_tag"}}


def card() -> dict:
    return {"name": "Create New Lead", "type": "create_opportunity", "attributes": {
        "fields": [], "type": "create_opportunity", "pipeline_id": PIPELINE, "pipeline_stage_id": NEW_LEAD,
        "opportunity_name": "{{contact.name}} - Instant Quote", "opportunity_source": "Website Instant Quote",
        "monetary_value": W % "quotedMonthly", "opportunity_status": "open"}}


SMS = ("💰 NEW INSTANT QUOTE - " + W % "leadType" + "\n\nName: {{contact.name}}\nPhone: {{contact.phone}}\n"
       "Email: {{contact.email}}\nZIP: " + W % "zip" + "\nQuote: $" + W % "quotedMonthly" + "/mo\nNeeds: " + W % "serviceNeeded" + " (" + W % "propertyType" + ")\nPool: "
       + W % "poolType" + ", " + W % "poolSize" + ", " + W % "plan" + "\nProperty: " + W % "propertyName"
       + "\n\nSource: Website Instant Quote")


def alerts(test_to: str | None) -> list[dict]:
    lines = ["<strong>💰 NEW INSTANT QUOTE FROM YOUR WEBSITE</strong>", "Type: " + W % "leadType",
             "Name: {{contact.name}}", "Phone: {{contact.phone}}", "Email: {{contact.email}}",
             "Property type: " + W % "propertyType" + " · What they need: " + W % "serviceNeeded",
             "Address: " + W % "street" + ", " + W % "city" + " " + W % "zip",
             "Quoted price: $" + W % "quotedMonthly" + "/month (" + W % "trial" + ")",
             "Pool: " + W % "poolType" + " · " + W % "poolSize" + " · " + W % "plan",
             "Attached spa: " + W % "attachedSpa" + " · Heavy tree debris: " + W % "heavyTreeDebris",
             "Preferred start: " + W % "preferredStart", "Gate / access: " + W % "accessNotes",
             "Property: " + W % "propertyName" + " · Role: " + W % "role" + " · Pools and spas: " + W % "poolsAndSpas",
             "Message: " + W % "message", "Text messages OK: " + W % "smsConsent"]
    html = "".join(P.format(x) for x in lines)
    subject = "💰 Instant quote (" + W % "leadType" + "): {{contact.name}}"
    if test_to:
        return [{"name": "Alert (TEST → e-mail)", "type": "internal_notification", "attributes": {"type": "email", "email": {
            "isCloned": False, "userType": "custom_email", "to": test_to, "subject": "[TEST Cleverblu] " + subject,
            "html": P.format(SMS.replace("\n", "<br/>")) + "<br/>" + html, "attachments": []}}}]
    return [
        {"name": "New Quote SMS", "type": "internal_notification", "attributes": {"type": "sms", "sms": {
            "body": SMS, "selectedUser": [NOMAR], "userType": "user", "attachments": []}}},
        {"name": "New Quote Email", "type": "internal_notification", "attributes": {"type": "email", "email": {
            "isCloned": False, "userType": "custom_email", "to": INBOX, "subject": subject, "html": html,
            "attachments": []}}},
        {"name": "Add Task", "type": "task-notification", "attributes": {
            "title": "Call instant quote lead: {{contact.name}} {{contact.phone}}",
            "body": "<p style=\"margin:0px\">" + W % "leadType" + " · quoted $" + W % "quotedMonthly"
                    + "/mo. Call or text within one business day (the page promised it).</p>",
            "assignedTo": NOMAR, "dueDate": {"duration": 0, "unit": "days"}, "type": "task_notification",
            "__customInputs__": {}}}]


def type_if(field: str, value: str, label: str, yes: list, no: list) -> tuple:
    return ("ifv", field, value, label, yes, no)


def chain(cf: dict, test_to: str | None) -> list:
    return [contact(), set_fields(cf), tag("new lead", "instant quote"), card(), *alerts(test_to),
            ("if", cf["Instant Quote Type"], "Commercial", [tag("instant quote - commercial")],
             [("if", cf["Instant Quote Type"], "Outside weekly route", [tag("instant quote - outside route")],
               [tag("instant quote - residential")])])]


def to_tpl(items: list) -> list[dict]:
    """bw_forms.build compares the field with "yes"; here the value is the tuple's 3rd item."""
    def conv(xs):
        out = []
        for x in xs:
            if isinstance(x, tuple) and x[0] == "if" and len(x) == 5:
                _, field, value, yes, no = x
                out.append(("if", field, f"{value}::{value}", conv(yes), conv(no)))
            else:
                out.append(x)
        return out
    tpl = build(conv(items))
    for s in tpl:
        if s.get("type") == "if_else" and s.get("nodeType") == "condition-node":
            label = s["attributes"]["conditionName"]
            value = label.split("::")[0]
            s["name"] = s["attributes"]["conditionName"] = f"Type = {value}"
            for b in s["attributes"]["branches"]:
                for seg in b["segments"]:
                    for c in seg["conditions"]:
                        c["conditionValue"] = value
    return tpl


def ensure(a: Agency) -> dict:
    have = {c["name"]: c["id"] for c in a.custom_fields(LOC)}
    for name, dtype in FIELDS.items():
        if name not in have:
            made = a.call("POST", SERVICES, f"/locations/{LOC}/customFields",
                          body={"name": name, "dataType": dtype, "model": "contact"})
            have[name] = (made.get("customField") or made)["id"]
            print(f"   + field {name}")
    tags = {t["name"].lower() for t in a.tags(LOC)}
    for t in TAGS:
        if t not in tags:
            a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": t})
            print(f"   + tag {t}")
    return have


def upsert(a: Agency, tpl: list[dict]) -> str:
    existing = {w["name"]: w["id"] for w in a.workflows(LOC)}
    wid = existing.get(NAME)
    bdir = ROOT / "backup" / "cleverblu"
    bdir.mkdir(parents=True, exist_ok=True)
    if wid:
        live = a.workflow(LOC, wid)
        (bdir / f"workflow-{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live))
        version = live.get("version", 1)
    else:
        r = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": NAME, "status": "draft"})
        wid, version = r.get("id") or r.get("_id"), 1
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={
        "name": NAME, "version": version, "status": "published", "allowMultiple": True,
        "allowMultipleOpportunity": False, "workflowData": {"templates": tpl}})
    hooks = [t for t in a.triggers(LOC, wid) if not t.get("deleted") and t["type"] == "inbound_webhook"]
    trig = {"type": "inbound_webhook", "name": "Instant quote calculator (cleverblu.com)", "masterType": "highlevel",
            "schedule_config": {}, "conditions": [], "workflowId": wid, "workflow_id": wid, "location_id": LOC,
            "actions": [{"workflow_id": wid, "type": "add_to_workflow"}], "targetActionId": tpl[0]["id"]}
    if hooks:
        tid = hooks[0]["id"]
    else:
        tid = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=trig)["id"]
    a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{tid}", body={**trig, "id": tid})
    return HOOK.format(loc=LOC, tid=tid)


BASE = {"source": "Website instant quote", "phone": "", "street": "100 Test Way", "city": "Altamonte Springs",
        "agreedToTerms": True, "smsConsent": False, "propertyType": "Home", "serviceNeeded": "Weekly service", "submittedAt": "2026-12-01T18:00:00Z"}
SAMPLES = {
    "instant quote - residential": {**BASE, "leadType": "Residential weekly service", "poolType": "Screened pool",
                                    "poolSize": "Medium", "plan": "Full service", "attachedSpa": True,
                                    "heavyTreeDebris": False, "quotedMonthly": 170,
                                    "trial": "2 weeks (14 calendar days from first day of service)",
                                    "firstName": "ZZ TEST", "lastName": "Quote Residential", "email": "zz-cb-res@example.com",
                                    "phone": "+14075550191", "zip": "32714", "preferredStart": "Next week",
                                    "accessNotes": "side gate"},
    "instant quote - outside route": {**BASE, "leadType": "Outside weekly route", "poolType": "Open pool",
                                      "poolSize": "Large", "plan": "Chemical only", "attachedSpa": False,
                                      "heavyTreeDebris": False, "firstName": "ZZ TEST", "lastName": "Quote Outside",
                                      "email": "zz-cb-out@example.com", "phone": "+14075550192", "zip": "34747",
                                      "city": "Kissimmee", "message": "Test - outside route"},
    "instant quote - commercial": {**BASE, "leadType": "Commercial", "poolType": "Commercial",
                                   "propertyType": "Commercial", "serviceNeeded": "Commercial service",
                                   "propertyName": "ZZ Test HOA", "role": "Property manager", "poolsAndSpas": "2 pools, 1 spa",
                                   "firstName": "ZZ TEST", "lastName": "Quote Commercial", "email": "zz-cb-com@example.com",
                                   "phone": "+14075550193", "zip": "32801", "city": "Orlando", "message": "Test - commercial"},
}


def cleanup(a: Agency, test_to: str | None = None) -> None:
    """Test contacts + the contact GHL creates for the custom_email alert recipient (3/12: 8 accounts had one)."""
    if test_to:
        for c in a.call("GET", SERVICES, "/contacts/", params={"locationId": LOC, "query": test_to}).get("contacts", []):
            if (c.get("email") or "").lower() == test_to.lower() and not c.get("phone") and not c.get("tags"):
                a.call("DELETE", SERVICES, f"/contacts/{c['id']}")
    for s in SAMPLES.values():
        for c in a.call("GET", SERVICES, "/contacts/", params={"locationId": LOC, "query": s["email"]}).get("contacts", []):
            if c.get("email") == s["email"]:
                for o in a.call("GET", SERVICES, "/opportunities/search",
                                params={"location_id": LOC, "contact_id": c["id"]}).get("opportunities", []):
                    a.call("DELETE", SERVICES, f"/opportunities/{o['id']}")
                a.call("DELETE", SERVICES, f"/contacts/{c['id']}")


def check(a: Agency, cf: dict) -> int:
    bad = 0
    for want, s in SAMPLES.items():
        found = [c for c in a.call("GET", SERVICES, "/contacts/", params={"locationId": LOC, "query": s["email"]})
                 .get("contacts", []) if c.get("email") == s["email"]]
        if not found:
            print(f"   ✗ {want}: no contact")
            bad += 1
            continue
        c = a.call("GET", SERVICES, f"/contacts/{found[0]['id']}")["contact"]
        vals = {f["id"]: f.get("value") for f in c.get("customFields") or []}
        ops = a.call("GET", SERVICES, "/opportunities/search",
                     params={"location_id": LOC, "contact_id": c["id"]}).get("opportunities", [])
        others = [t for t in TAGS[2:] if t != want and t in (c.get("tags") or [])]
        probs = []
        if want not in (c.get("tags") or []) or others or "instant quote" not in (c.get("tags") or []):
            probs.append(f"tags {c.get('tags')}")
        if vals.get(cf["Instant Quote Type"]) != s["leadType"]:
            probs.append(f"type {vals.get(cf['Instant Quote Type'])!r}")
        if not ops or ops[0].get("pipelineStageId") != NEW_LEAD:
            probs.append(f"card {[(o.get('pipelineStageId'), o.get('monetaryValue')) for o in ops]}")
        if (c.get("postalCode") or "") != s["zip"] or (c.get("city") or "") != s["city"] or c.get("phone") != s["phone"]:
            probs.append(f"address/phone {c.get('address1')!r} {c.get('city')!r} {c.get('postalCode')!r} {c.get('phone')!r}")
        print(f"   {'✓' if not probs else '✗'} {want}: card value {ops[0].get('monetaryValue') if ops else None}"
              f" · details {str(vals.get(cf['Instant Quote Details']))[:90]!r}" + (f" · {probs}" if probs else ""))
        bad += bool(probs)
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["plan", "test", "live"])
    ap.add_argument("--to")
    ap.add_argument("--keep", action="store_true", help="test: keep the test contacts")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    if args.mode == "plan":
        tpl = to_tpl(chain({n: f"<{n}>" for n in FIELDS}, None))
        print(f"{NAME}: {len(tpl)} nodes · " + " → ".join(s["name"] for s in tpl if s.get("nodeType") is None))
        return 0
    if args.mode == "test" and not args.to:
        ap.error("--to is required in test mode")
    cf = ensure(a)
    url = upsert(a, to_tpl(chain(cf, args.to if args.mode == "test" else None)))
    print(f"   ✓ {NAME} published ({args.mode}) · {url}")
    (ROOT / "backup" / "cleverblu" / "instant-quote-url.txt").write_text(url + "\n")
    if args.mode != "test":
        return 0
    cleanup(a)
    time.sleep(5)
    for name, body in SAMPLES.items():
        r = requests.post(url, json=body, headers={"Origin": "https://cleverblu.com"}, timeout=30)
        print(f"   POST {name}: HTTP {r.status_code}")
        time.sleep(3)
    time.sleep(45)
    bad = check(a, cf)
    if not args.keep:
        cleanup(a, args.to)
        print("   test contacts/cards deleted")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
