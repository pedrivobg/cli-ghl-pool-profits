#!/usr/bin/env python3
"""WP Pools: Early Buy 2027 reservation page → Pool Profits CRM (Frank 31/12, Basecamp 10627290664 + ClickUp 1k5hqkfjnzy).

Frank built the page (funnel "WP Pools – Early Buy 2027", page vcPonrY0ocMzd9rU1hGg, one custom-code block); its
form only showed "Preview only". This script:
  1. pipeline "Early Buy 2027" (New Request → Contacted → Confirmed → Paid → Not Booked);
  2. contact fields Early Buy Services / Early Buy Estimated Total / Early Buy Details;
  3. workflow "Early Buy 2027 - Reservation Request" (inbound webhook): contact (name, e-mail, phone, address, city,
     ZIP) → fields → tag "early buy 2027" → card in New Request (value = estimated total) → e-mail to Ryan + Aubrey
     (no SMS: the account's A2P isn't approved yet, texts fail 30034) → task for Ryan → confirmation e-mail to the
     customer;
  4. page: the submit handler POSTs the form + selected items + total to the hook (CORS open) and goes to the
     confirmation step (in the builder preview it shows a thank-you message instead).
Payment stays manual (Frank). GET + backup before any write.

    python3 scripts/wp_early_buy.py plan
    python3 scripts/wp_early_buy.py test --to pedro@poolprofits.com    # alerts to the tester, 1 POST, cleanup
    python3 scripts/wp_early_buy.py live                                # alerts to Ryan + Aubrey
    python3 scripts/wp_early_buy.py page [--apply]                      # wire the page's form to the hook
"""
from __future__ import annotations

import argparse
import json
import time

import requests

from _common import ROOT, load_dotenv
from bw_forms import build, nid  # noqa: F401

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC = "76DHw4YX0Tycmqcu1Ddb"           # WP Pools Ponds and spas
FUNNEL, PAGE = "5MRNvKgRBkwQDUJ1rB40", "vcPonrY0ocMzd9rU1hGg"
RYAN = "iSPdjXS7cZyrvCrU4khw"
AUBREY = "RmXGNEmMDgIeIFF02qxT"
TEAM: list[str] = []   # Ryan + Aubrey e-mails, read from their users at runtime
PIPE = "Early Buy 2027"
STAGES = ["New Request", "Contacted", "Confirmed", "Paid", "Not Booked"]
NAME = "Early Buy 2027 - Reservation Request"
TAG = "early buy 2027"
HOOK = "https://services.leadconnectorhq.com/hooks/{loc}/webhook-trigger/{tid}"
W = "{{inboundWebhookRequest.%s}}"
FIELDS = {"Early Buy Services": "LARGE_TEXT", "Early Buy Estimated Total": "TEXT", "Early Buy Details": "LARGE_TEXT"}
P = '<p style="margin:0px;font-family:arial,helvetica,sans-serif;font-size:15px;">{}</p>'
BDIR = ROOT / "backup" / "wp-pools-ponds-and-spas"
DETAILS = ("Preferred timing: " + W % "timing" + "\nPayment: " + W % "payment" + "\nNotes: " + W % "notes"
           + "\nSubmitted: " + W % "submittedAt")


def contact() -> dict:
    std = [("firstName", "firstName", "First Name"), ("lastName", "lastName", "Last Name"), ("email", "email", "Email"),
           ("phone", "phone", "Phone"), ("address1", "address", "Street Address"), ("city", "city", "City"),
           ("postalCode", "zip", "Postal Code")]
    return {"name": "Create / update contact", "type": "create_update_contact", "attributes": {
        "type": "create_update_contact",
        "fields": [{"field": f, "value": W % k, "title": t, "type": "text"} for f, k, t in std]}}


def set_fields(cf: dict) -> dict:
    pairs = {"Early Buy Services": W % "services", "Early Buy Estimated Total": W % "totalText",
             "Early Buy Details": DETAILS}
    return {"name": "Save reservation", "type": "update_contact_field", "attributes": {
        "type": "update_contact_field", "actionType": "update_field_data",
        "fields": [{"field": cf[n], "value": v, "title": n, "type": "text", "date": ""} for n, v in pairs.items()]}}


def card(pipe: str, stage: str) -> dict:
    return {"name": "Create Early Buy request", "type": "create_opportunity", "attributes": {
        "fields": [], "type": "create_opportunity", "pipeline_id": pipe, "pipeline_stage_id": stage,
        "opportunity_name": "{{contact.name}} - Early Buy 2027", "opportunity_source": "Early Buy 2027 page",
        "monetary_value": W % "total", "opportunity_status": "open"}}


def alerts(test_to: str | None) -> list[dict]:
    lines = ["<strong>🏊 NEW EARLY BUY 2027 RESERVATION REQUEST</strong>", "Name: {{contact.name}}",
             "Phone: {{contact.phone}}", "Email: {{contact.email}}",
             "Pool address: " + W % "address" + ", " + W % "city" + " " + W % "zip", "",
             "<strong>Selected:</strong>", W % "servicesHtml",
             "<strong>Estimated subtotal: " + W % "totalText" + "</strong> (before tax and card fee)", "",
             "Preferred timing: " + W % "timing", "Preferred payment: " + W % "payment", "Notes: " + W % "notes", "",
             "It's in the Early Buy 2027 pipeline (New Request). Confirm availability and pricing with the customer, "
             "then move the card to Confirmed."]
    html = "".join(P.format(x) if x else "<br>" for x in lines)
    subject = "Early Buy request: {{contact.name}} (" + W % "totalText" + ")"
    out = []
    for to in ([test_to] if test_to else TEAM):
        out.append({"name": f"Email {to.split('@')[0]}", "type": "internal_notification", "attributes": {
            "type": "email", "email": {"isCloned": False, "userType": "custom_email", "to": to,
                                       "subject": ("[TEST WP Pools] " if test_to else "") + subject, "html": html,
                                       "attachments": []}}})
    out.append({"name": "Add Task", "type": "task-notification", "attributes": {
        "title": "Early Buy request: {{contact.name}} {{contact.phone}}",
        "body": "<p style=\"margin:0px\">Selected: " + W % "services" + " · estimated " + W % "totalText"
                + ". Confirm availability, pricing and payment with the customer.</p>",
        "assignedTo": RYAN, "dueDate": {"duration": 1, "unit": "days"}, "type": "task_notification",
        "__customInputs__": {}}})
    return out


PHONE = [""]


def confirmation() -> dict:
    paras = ["Hi {{contact.first_name}},",
             "Thanks for your Early Buy 2027 reservation request! Here's what you picked:",
             W % "servicesHtml",
             "<strong>Estimated subtotal: " + W % "totalText" + "</strong>",
             "This is a request, not a final booking yet. Our team will reach out to confirm availability, final "
             "pricing, taxes, payment and scheduling. Checks and wire transfers have no extra fees; credit card "
             "payments include a 3% fee.",
             "Questions? Call or text us at " + PHONE[0] + ".",
             "Thank you,<br>WP Pools Ponds &amp; Spas"]
    return {"name": "Confirmation email to customer", "type": "email",
            "attributes": {"fieldDefaults": {}, "conditions": [], "attachments": [],
                           "trackingOptions": {"hasTrackingLinks": False, "hasUtmTracking": False, "hasTags": False},
                           "from_name": "WP Pools Ponds & Spas", "from_email": "",
                           "subject": "We got your Early Buy 2027 request", "html": "<br>".join(P.format(x) for x in paras)}}


def ensure(a: Agency, apply: bool) -> tuple[dict, str, str]:
    have = {c["name"]: c["id"] for c in a.custom_fields(LOC)}
    for name, dtype in FIELDS.items():
        if name not in have and apply:
            made = a.call("POST", SERVICES, f"/locations/{LOC}/customFields",
                          body={"name": name, "dataType": dtype, "model": "contact"})
            have[name] = (made.get("customField") or made)["id"]
            print(f"   + field {name}")
    if TAG not in {t["name"].lower() for t in a.tags(LOC)} and apply:
        a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": TAG})
        print(f"   + tag {TAG}")
    pipe = next((p for p in a.pipelines(LOC) if p["name"] == PIPE), None)
    if not pipe and apply:
        a.call("POST", SERVICES, "/opportunities/pipelines", body={"locationId": LOC, "name": PIPE, "stages": [
            {"name": s, "position": i, "showInFunnel": True, "showInPieChart": True} for i, s in enumerate(STAGES)]})
        for _ in range(10):
            time.sleep(5)
            pipe = next((p for p in a.pipelines(LOC) if p["name"] == PIPE), None)
            if pipe:
                break
        print(f"   + pipeline {PIPE}")
    if not pipe:
        return have, "<pipe>", "<stage>"
    stage = next(s["id"] for s in pipe["stages"] if s["name"] == STAGES[0])
    return have, pipe["id"], stage


def upsert(a: Agency, tpl: list[dict]) -> str:
    wid = {w["name"]: w["id"] for w in a.workflows(LOC)}.get(NAME)
    BDIR.mkdir(parents=True, exist_ok=True)
    if wid:
        live = a.workflow(LOC, wid)
        (BDIR / f"workflow-{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live))
        version = live.get("version", 1)
    else:
        r = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": NAME, "status": "draft"})
        wid, version = r.get("id") or r.get("_id"), 1
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={
        "name": NAME, "version": version, "status": "published", "allowMultiple": True,
        "allowMultipleOpportunity": False, "workflowData": {"templates": tpl}})
    hooks = [t for t in a.triggers(LOC, wid) if not t.get("deleted") and t["type"] == "inbound_webhook"]
    trig = {"type": "inbound_webhook", "name": "Early Buy 2027 page", "masterType": "highlevel",
            "schedule_config": {}, "conditions": [], "workflowId": wid, "workflow_id": wid, "location_id": LOC,
            "actions": [{"workflow_id": wid, "type": "add_to_workflow"}], "targetActionId": tpl[0]["id"]}
    tid = hooks[0]["id"] if hooks else a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=trig)["id"]
    a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{tid}", body={**trig, "id": tid})
    url = HOOK.format(loc=LOC, tid=tid)
    (BDIR / "early-buy-hook.txt").write_text(url + "\n")
    return url


SAMPLE = {"firstName": "ZZ TEST", "lastName": "Early Buy", "email": "",  # set to <tester>+zzwpearly@<domain> in test mode
         
          "phone": "+15555550147", "address": "100 Test Way", "city": "Ionia", "zip": "48846",
          "timing": "Spring opening", "payment": "Check", "notes": "test - ignore",
          "services": "1 × Opening & Closing Bundle ($650); 1 × Clean Salt Cell ($65)",
          "servicesHtml": "1 × Opening &amp; Closing Bundle — $650<br>1 × Clean Salt Cell — $65",
          "total": 715, "totalText": "$715", "itemCount": 2, "page": "test", "submittedAt": "2026-12-31T12:00:00Z"}


def find(a: Agency, email: str) -> list[dict]:
    return [c for c in a.call("GET", SERVICES, "/contacts/", params={"locationId": LOC, "query": email}).get("contacts", [])
            if (c.get("email") or "").lower() == email.lower()]


def cleanup(a: Agency, test_to: str | None) -> None:
    for c in find(a, SAMPLE["email"]):
        for o in a.call("GET", SERVICES, "/opportunities/search",
                        params={"location_id": LOC, "contact_id": c["id"]}).get("opportunities", []):
            a.call("DELETE", SERVICES, f"/opportunities/{o['id']}")
        a.call("DELETE", SERVICES, f"/contacts/{c['id']}")
    if test_to:
        for c in find(a, test_to):
            if not c.get("phone") and not c.get("tags"):
                a.call("DELETE", SERVICES, f"/contacts/{c['id']}")


# ---- page --------------------------------------------------------------------------------------------------------
OLD_SUBMIT = ('feedback.textContent=Object.keys(selected).length?"Preview only: your reservation selections are ready. '
              'No request or contact information was sent. In the final GHL page, this will trigger a confirmation and '
              'notify the WP Pools team.":"Please select at least one service before requesting a reservation.";'
              'feedback.classList.add("show");feedback.scrollIntoView({behavior:"smooth",block:"center"})')
NEW_SUBMIT = ('if(!Object.keys(selected).length){feedback.textContent="Please select at least one service before requesting '
              'a reservation.";feedback.classList.add("show");feedback.scrollIntoView({behavior:"smooth",block:"center"});'
              'return}const v=id=>(document.getElementById(id)||{}).value||"";let total=0,quoted=false;const lines=[];'
              'for(const [id,n] of Object.entries(selected)){const p=products[id];total+=(p.price||0)*n;if(p.price===null)'
              'quoted=true;lines.push(n+" × "+p.name+" ("+(p.price===null?"TBD":money(p.price*n))+")")}'
              'const esc=s=>s.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");'
              'const data={firstName:v("first"),lastName:v("last"),email:v("email"),phone:v("phone"),address:v("address"),'
              'city:v("city"),zip:v("zip"),timing:v("dates"),payment:v("payment"),notes:v("notes"),services:lines.join("; "),'
              'servicesHtml:lines.map(esc).join("<br>"),total:total,totalText:money(total)+(quoted?" + items to be quoted":""),'
              'itemCount:lines.length,page:location.href,submittedAt:new Date().toISOString()};'
              'const btn=e.target.querySelector("button[type=submit]");btn.disabled=true;btn.textContent="Sending...";'
              'fetch("__HOOK__",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)})'
              '.then(r=>{if(!r.ok)throw new Error(r.status);if(location.pathname.indexOf("/preview/")<0){'
              'location.href=location.pathname.replace(/[^/]*$/,"early-buy-confirmation");return}'
              'feedback.textContent="Thank you! Your Early Buy request was sent. Our team will contact you to confirm.";'
              'feedback.classList.add("show")}).catch(()=>{btn.disabled=false;btn.textContent="Submit Early Buy Reservation '
              'Request";feedback.textContent="Something went wrong sending your request. Please try again or call/text '
              '__PHONE__.";feedback.classList.add("show")})')


def page(a: Agency, apply: bool) -> int:
    url = (BDIR / "early-buy-hook.txt").read_text().strip()
    pg = a.get(BACKEND, f"/funnels/page/{PAGE}")
    pg = pg.get("page", pg)
    live = requests.get(pg["pageDataDownloadUrl"], timeout=60).json()
    blob = json.dumps(live)
    el = live["sections"][0]["elements"][2]["extra"]["customCode"]["value"]
    code = el["rawCustomCode"]
    new = NEW_SUBMIT.replace("__HOOK__", url)
    if new in code or f'fetch("{url}"' in code:
        print("   page already wired")
        return 0
    if OLD_SUBMIT not in code:
        print("   ✗ submit handler not found (page changed?)")
        return 1
    print(f"   page: submit → {url}")
    if not apply:
        return 0
    BDIR.mkdir(parents=True, exist_ok=True)
    (BDIR / f"page-{PAGE}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps({"page": pg, "pageData": json.loads(blob)}))
    el["rawCustomCode"] = code.replace(OLD_SUBMIT, new)
    a.call("POST", BACKEND, f"/funnels/builder/autosave/{PAGE}",
           body={"funnelId": FUNNEL, "pageData": live, "pageVersion": pg.get("pageVersion") or 1, "pageType": "live",
                 "manualSave": True, "meta": pg.get("meta") or {},
                 "integrations": (pg.get("versionHistory") or [{}])[0].get("integrations") or {}})
    time.sleep(5)
    pg2 = a.get(BACKEND, f"/funnels/page/{PAGE}")
    pg2 = pg2.get("page", pg2)
    back = requests.get(pg2["pageDataDownloadUrl"], timeout=60).json()
    ok = new in back["sections"][0]["elements"][2]["extra"]["customCode"]["value"]["rawCustomCode"]
    print(f"   {'✓' if ok else '✗'} page saved")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["plan", "test", "live", "page"])
    ap.add_argument("--to")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    loc = a.location(LOC)
    assert loc["name"].startswith("WP Pools")
    global NEW_SUBMIT
    users = {u["id"]: u for u in a.users(LOC)}
    TEAM[:] = [users[RYAN]["email"], users[AUBREY]["email"]]
    phone = (loc.get("phone") or "")[-10:]
    pretty = f"({phone[:3]}) {phone[3:6]}-{phone[6:]}"
    NEW_SUBMIT = NEW_SUBMIT.replace("__PHONE__", pretty)
    PHONE[0] = pretty
    if args.to:
        u, d = args.to.split("@")
        SAMPLE["email"] = f"{u}+zzwpearly@{d}"
    if args.mode == "page":
        return page(a, args.apply)
    cf, pipe, stage = ensure(a, args.mode != "plan")
    test_to = args.to if args.mode == "test" else None
    tpl = build([contact(), set_fields({n: cf.get(n, f"<{n}>") for n in FIELDS}),
                 {"name": "Add Tag " + TAG, "type": "add_contact_tag", "attributes": {"tags": [TAG], "type": "add_contact_tag"}},
                 card(pipe, stage), *alerts(test_to), confirmation()])
    if args.mode == "plan":
        print(f"{NAME}: " + " → ".join(s["name"] for s in tpl))
        return 0
    if args.mode == "test" and not args.to:
        ap.error("--to is required in test mode")
    url = upsert(a, tpl)
    print(f"   ✓ {NAME} published ({args.mode}) · {url}")
    if args.mode != "test":
        return 0
    cleanup(a, None)
    time.sleep(3)
    r = requests.post(url, json=SAMPLE, headers={"Origin": "https://link.wppools.com"}, timeout=30)
    print(f"   POST: HTTP {r.status_code} · CORS {r.headers.get('access-control-allow-origin')}")
    time.sleep(45)
    bad = 0
    cs = find(a, SAMPLE["email"])
    if not cs:
        print("   ✗ no contact")
        return 1
    c = a.call("GET", SERVICES, f"/contacts/{cs[0]['id']}")["contact"]
    vals = {f["id"]: f.get("value") for f in c.get("customFields") or []}
    ops = a.call("GET", SERVICES, "/opportunities/search", params={"location_id": LOC, "contact_id": c["id"]}).get("opportunities", [])
    print(f"   contact {c.get('firstName')} {c.get('lastName')} {c.get('phone')} {c.get('address1')} {c.get('city')} {c.get('postalCode')} tags={c.get('tags')}")
    print(f"   fields: {[vals.get(cf[n]) for n in FIELDS]}")
    print(f"   cards: {[(o.get('pipelineId') == pipe, o.get('pipelineStageId') == stage, o.get('monetaryValue'), o.get('name')) for o in ops]}")
    if not ops or TAG not in (c.get("tags") or []) or vals.get(cf["Early Buy Estimated Total"]) != "$715":
        bad = 1
    if not args.keep:
        cleanup(a, args.to)
        print("   test contact/card deleted")
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
