#!/usr/bin/env python3
"""Bonneville: Atif's Meta Ads hot tub repair quiz page → CRM (Val, ClickUp 1k5hqkfj51e, 29/12).

Live 29/12: go.bonnevillepool.com/hot-tub-repair-meta (funnel IXZ7YP0qLiklWG8Kjcs3, Meta number (385) 332-8354) embeds the
form "Bonneville — Meta Hot Tub Repair Quiz" (zjdjUF2bOEI6lwl36eod), thank-you /hot-tub-repair-meta/thank-you. No
workflow listened to that form. This creates "Meta Ads LP - Hot Tub Repair Quiz" as a copy of the live "Google Ads LP -
Pool & Hot Tub Repair" (spam/DND → nothing, same lead in 24 h → nothing, current customer → alert marked EXISTING
CUSTOMER, new lead → tags meta ads / meta ads form - hot tub repair / new lead, Service Requested + Landing Page, card in
Pool Leads > New Lead with source "Meta Ads - Form Fill", SMS + e-mail to Justin with the quiz answers, confirmation SMS
+ e-mail, service-area ZIP tag). The Google Ads conversion step is dropped. It also writes redirect_url on the form
(the GET only had redirectUrl → the widget would reload the page instead of opening the thank-you page).
Google Ads flows/forms untouched. GET + backup before any write.

    python3 scripts/bn_meta_lp.py plan | test | apply
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
import uuid

from _common import ROOT, keep_redirect, load_dotenv
import ps_ads_forms as ps
from sc_ads_launch import latest_form, save_form

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC = "DeSfqW31OleIiU7eUt35"
ps.LOC = LOC
BASE = "Google Ads LP - Pool & Hot Tub Repair"
NAME = "Meta Ads LP - Hot Tub Repair Quiz"
FORM = "zjdjUF2bOEI6lwl36eod"
THANKS = "https://go.bonnevillepool.com/hot-tub-repair-meta/thank-you"
SOURCE = "Meta Ads - Form Fill"
TAG_MAIN, TAG_24H = "meta ads form - hot tub repair", "meta ads lp repair 24h"
TAGS = [TAG_MAIN, "new lead", "meta ads", TAG_24H]
PAGE = "Meta Ads LP - Hot Tub Repair Quiz (/hot-tub-repair-meta)"
BDIR = ROOT / "backup" / "bonneville-meta-lp"
TEST_EMAIL = "pedro@poolprofits.com"

SWAPS = [
    ("google ads form - pool and hot tub repair", TAG_MAIN), ("google ads lp repair 24h", TAG_24H),
    ("NEW GOOGLE ADS LEAD - POOL EQUIPMENT & HOT TUB REPAIR", "NEW META ADS LEAD - HOT TUB REPAIR QUIZ"),
    ("New Google Ads lead (Pool Equipment & Hot Tub Repair)", "New Meta Ads lead (Hot Tub Repair)"),
    ("New lead from a Google Ads landing page", "New lead from the Meta Ads hot tub repair page"),
    ("Source: Google Ads landing page", "Source: Meta Ads landing page (Facebook / Instagram)"),
    ("Source:</b> Google Ads landing page", "Source:</b> Meta Ads landing page (Facebook / Instagram)"),
    ("Service: Pool Equipment & Hot Tub Repair", "Service: Hot Tub Repair"),
    ("Service:</b> Pool Equipment & Hot Tub Repair", "Service:</b> Hot Tub Repair"),
    ("Repair type: {{contact.repair_type}}", "Symptom: {{contact.hot_tub_symptom}}"),
    ("Repair type:</b> {{contact.repair_type}}", "Symptom:</b> {{contact.hot_tub_symptom}}"),
    ("Issue: {{contact.issue_description}}", "What they noticed: {{contact.issue_description}}"),
    ("Issue:</b> {{contact.issue_description}}", "What they noticed:</b> {{contact.issue_description}}"),
    ("about your {{contact.repair_type}} repair", "about your hot tub repair"),
]


def backup(name: str, data) -> None:
    BDIR.mkdir(parents=True, exist_ok=True)
    (BDIR / f"{name}-{int(time.time())}.json").write_text(json.dumps(data, indent=1))


def drop_brand_lines(text: str) -> str:
    """The quiz has no brand/model question: remove that line from the alerts."""
    text = text.replace("\nBrand / model: {{contact.brand__model}}", "")
    i = text.find("<b>Brand / model:</b>")
    if i >= 0:
        start, end = text.rfind("<p", 0, i), text.find("</p>", i) + 4
        text = text[:start] + text[end:]
    return text


def build(templates: list[dict], test: bool) -> list[dict]:
    tpl = copy.deepcopy(templates)
    raw = json.dumps(tpl, ensure_ascii=False)
    for s in tpl:
        raw = raw.replace(s["id"], str(uuid.uuid4()))
    for old, new in SWAPS:
        raw = raw.replace(old, new)
    tpl = json.loads(raw)
    by_id = {s["id"]: s for s in tpl}
    for s in tpl:
        at = s.get("attributes") or {}
        if s.get("type") == "add_contact_tag" and TAG_MAIN in (at.get("tags") or []):
            at["tags"] = TAGS
        if s.get("type") == "create_opportunity":
            at["opportunity_source"] = SOURCE
        if s.get("type") == "update_contact_field":
            for f in at.get("fields") or []:
                if f.get("title") == "Service Requested":
                    f["value"] = "Hot Tub Repair"
                if f.get("title") == "Landing Page":
                    f["value"] = PAGE
        if s.get("type") == "internal_notification":
            box = at.get("sms") or at.get("email") or {}
            for k in ("body", "html"):
                if k in box:
                    box[k] = drop_brand_lines(box[k])
            if test and at.get("type") == "email":
                at["email"]["to"] = TEST_EMAIL
                at["email"]["subject"] = "ZZ TEST " + (at["email"].get("subject") or "")
    drop = [x for x in tpl if x.get("type") == "google_adword" or (test and x.get("type") == "internal_notification"
            and (x.get("attributes") or {}).get("type") == "sms")]  # test: no text to Justin; e-mail alert goes to Pedro
    for s in drop:
        prev = next(x for x in tpl if x.get("next") == s["id"])
        prev["next"] = s.get("next")
        if s.get("next"):
            by_id[s["next"]]["parentKey"] = prev["id"]
        tpl.remove(s)
    left = json.dumps(tpl).lower()
    for bad in ("google ads", "adwords", "repair_type", "brand__model"):
        if bad in left:
            sys.exit(f"sobrou '{bad}' no fluxo novo")
    return tpl


def publish(a: Agency, wid: str, name: str, folder: str | None) -> None:
    live = a.workflow(LOC, wid)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": name, "version": live.get("version", 1),
           "status": "published", "parentId": folder, "allowMultiple": True,
           "workflowData": {"templates": live["workflowData"]["templates"]}})
    time.sleep(3)


def find_contact(a: Agency, email: str) -> list[str]:
    r = a.call("POST", SERVICES, "/contacts/search", body={"locationId": LOC, "pageLimit": 20,
               "filters": [{"field": "email", "operator": "eq", "value": email}]})
    return [c["id"] for c in r.get("contacts", [])]


def test(a: Agency, base: dict, folder: str | None) -> int:
    stamp = int(time.time())
    had_pedro = set(find_contact(a, TEST_EMAIL))
    wid = ps.create_flow(a, f"ZZ TEST {NAME}", folder, build(base["workflowData"]["templates"], True), publish=False)
    publish(a, wid, f"ZZ TEST {NAME}", folder)
    cid = a.call("POST", SERVICES, "/contacts/", body={
        "locationId": LOC, "firstName": "ZZ Test", "lastName": "meta quiz", "postalCode": "84037",
        "email": f"pedro+bn-meta-{stamp}@poolprofits.com",
        "customFields": [{"id": "bgZyqvSFTxyEhXlvylC9", "field_value": "Not heating"},
                         {"id": "c1JuAf7tc85gSzroiKAe", "field_value": "ZZ test - heater stopped"}]})["contact"]["id"]
    time.sleep(3)
    a.call("POST", SERVICES, f"/contacts/{cid}/workflow/{wid}", body={})
    time.sleep(50)
    c = a.call("GET", SERVICES, f"/contacts/{cid}")["contact"]
    tg = set(c.get("tags") or [])
    cf = {x["id"]: x.get("value") for x in c.get("customFields") or []}
    opps = a.call("GET", SERVICES, "/opportunities/search", params={"location_id": LOC, "contact_id": cid}).get(
        "opportunities", [])
    stage = next(s for s in base["workflowData"]["templates"] if s.get("type") == "create_opportunity")[
        "attributes"]["pipeline_stage_id"]
    checks = {
        "tags": set(TAGS) | {"service area zip"} <= tg and "adwords" not in tg,
        "card": len(opps) == 1 and opps[0].get("pipelineStageId") == stage and opps[0].get("source") == SOURCE,
        "fields": cf.get("TvKcZSo5cWbHyuUpImUY") == PAGE and cf.get("PK9IHoSdesbG5wqe5IYP") == "Hot Tub Repair"
        and cf.get("bgZyqvSFTxyEhXlvylC9") == "Not heating",
    }
    print(f"   tags {sorted(tg)}\n   cards {[(o.get('pipelineStageId'), o.get('source')) for o in opps]}")
    for k, ok in checks.items():
        print(f"   {'✓' if ok else '✗'} {k}")
    for o in opps:
        a.call("DELETE", SERVICES, f"/opportunities/{o['id']}")
    a.call("DELETE", SERVICES, f"/contacts/{cid}")
    for extra in set(find_contact(a, TEST_EMAIL)) - had_pedro:
        a.call("DELETE", SERVICES, f"/contacts/{extra}")
        print(f"   apagado contato criado pelo aviso por e-mail ({extra})")
    ps.drop_flow(a, wid)
    print("   limpo (card, contato e fluxo ZZ TEST apagados); avisos de teste foram para o Pedro")
    return 0 if all(checks.values()) else 1


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["plan", "test", "apply"])
    args = p.parse_args()
    load_dotenv()
    a = Agency()
    if "bonneville" not in a.location(LOC)["name"].lower():
        sys.exit("sub-conta errada")
    flows = {w["name"]: w["id"] for w in a.workflows(LOC)}
    base = a.workflow(LOC, flows[BASE])
    folder = base.get("parentId")
    if args.mode != "plan":
        for t in TAGS:
            try:
                a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": t})
            except Exception:  # noqa: BLE001 — already exists
                pass
    if args.mode == "test":
        return test(a, base, folder)
    form = latest_form(a, FORM)
    fa = form["formData"]["form"].get("formAction") or {}
    print(f"   form {form['name']}: redirect_url {fa.get('redirect_url')!r} → {THANKS}")
    print(f"   {NAME}: {'existe' if NAME in flows else 'cria'} (cópia de {BASE}, tags {TAGS}, fonte {SOURCE})")
    if args.mode == "plan":
        return 0
    backup(f"form-{FORM}", form)
    backup(f"workflow-{flows[BASE]}", base)
    fd = form["formData"]
    fd["form"]["formAction"] = {**fa, "actionType": "1", "redirectUrl": THANKS, "redirect_url": THANKS}
    save_form(a, FORM, form["name"], keep_redirect(fd))
    if NAME in flows:
        return 0
    tpl = build(base["workflowData"]["templates"], False)
    wid = ps.create_flow(a, NAME, folder, tpl, publish=False)
    body = ps.trigger_body(wid, FORM, tpl[0]["id"])
    t = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=body)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={**body, "id": t["id"]})
    time.sleep(2)
    publish(a, wid, NAME, folder)
    trs = [x for x in a.triggers(LOC, wid) if not x.get("deleted")]
    print(f"   ✓ {NAME} {wid} {a.workflow(LOC, wid).get('status')} · gatilhos "
          f"{[(x.get('type'), x.get('active'), x.get('conditions')) for x in trs]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
