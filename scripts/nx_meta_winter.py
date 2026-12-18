#!/usr/bin/env python3
"""NorTex: Facebook page for the $99 Complete Winter Inspection (Val, ClickUp 1k5hqkfevar, 18/12).

    python3 scripts/nx_meta_winter.py plan
    python3 scripts/nx_meta_winter.py test --to pedro@poolprofits.com   # ZZ TEST copy, ZZ contacts, all deleted
    python3 scripts/nx_meta_winter.py apply

Atif clones the Premium Weekly page (the Meta page) into a new URL with the winter offer; the CRM side is:
- Form "META ADS – WINTER INSPECTION" = copy of "META ADS – WEEKLY" (same fields: name, phone, email, address, consent),
  header "BOOK YOUR WINTER INSPECTION", button "BOOK YOUR INSPECTION", same redirect to the "Pool Service Appointment"
  calendar with name/email/phone filled (?full_name=&email=&phone=).
- Workflow "Meta Ads LP - Winter Inspection" = copy of the live "Meta Ads LP - Weekly" (spam/DND, 24 h repeat guard,
  current customer, new lead) with tags `meta ads - winter inspection` + `meta ads` + `facebook ads` (+ `new lead`), card
  in Pool Leads → New Lead (source "Meta Ads LP - Winter Inspection", $99), Meta "Lead" event, text + email to Fareed and
  the confirmation text/email (texting hours kept). Fires on the submit, so Fareed is told even if nobody books.
- "Appointment Booked -> Notify Fareed": the "Meta Ads weekly lead?" if/else (OR segment) also matches
  `meta ads - winter inspection` → Meta "Schedule" event for winter bookings too.
GET + backup before every PUT (backup/nortex-pools).
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import time
import uuid

from _common import ROOT, keep_redirect, load_dotenv
from bv_service_forms import latest_form_data
from pp_source_tags import refs_ok

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC = "k6nDPHktS2PySJoJuwpG"
WEEKLY_FLOW, BOOKED = "8d2d0344-d14b-41c8-9e3d-39044bf09cba", "5dd0dc33-7705-49bb-a31c-9d7b681c8739"
WEEKLY_FORM = "lxtvCbfxc4lDxC50Sifc"
FORM, FLOW = "META ADS – WINTER INSPECTION", "Meta Ads LP - Winter Inspection"
TAG, RECENT = "meta ads - winter inspection", "meta ads lp winter 24h"
BDIR = ROOT / "backup" / "nortex-pools"

TEXT = [  # (old, new) on the cloned workflow JSON
    ("meta ads lp weekly 24h", RECENT),
    ('"meta ads - weekly", "new lead", "meta ads"', f'"{TAG}", "new lead", "meta ads", "facebook ads"'),
    ("PREMIUM WEEKLY POOL CLEANING", "$99 WINTER INSPECTION"),
    ("Service: Weekly Pool Cleaning", "Service: $99 Complete Winter Inspection"),
    ("(Premium Weekly Pool Cleaning)", "($99 Winter Inspection)"),
    ("<b>Service:</b> Premium Weekly Pool Cleaning", "<b>Service:</b> $99 Complete Winter Inspection"),
    ("Meta Ads LP - Premium Weekly Pool Cleaning (/premium-weekly-pool-cleaning/)", "Meta Ads LP - $99 Winter Inspection (Facebook page)"),
    ('"value": "Weekly Pool Cleaning", "title": "Service"', '"value": "Other", "title": "Service"'),
    ('"opportunity_source": "Meta Ads LP - Weekly"', '"opportunity_source": "Meta Ads LP - Winter Inspection"'),
    ('"monetary_value": "280"', '"monetary_value": "99"'),
    ("thanks for requesting a free quote for premium weekly pool service from NorTex Pools! We received your info and "
     "will reach out shortly.",
     "thanks for your interest in the $99 Complete Winter Inspection from NorTex Pools! We received your info and will "
     "reach out shortly to confirm your visit."),
    ("We received your weekly pool service request", "We received your winter inspection request"),
    ("about premium weekly pool service. We received your request and will contact you shortly to go over your pool and "
     "your free quote.",
     "about the $99 Complete Winter Inspection (water analysis, up to 30 minutes of equipment inspection for leaks and "
     "pressure, and freeze guard verification for your main pump and water feature pumps). We received your request and "
     "will contact you shortly to confirm your visit."),
]


def clone_flow(src: list[dict], test_to: str | None = None) -> list[dict]:
    raw = json.dumps(src, ensure_ascii=False)
    for old, new in TEXT:
        if old not in raw:
            sys.exit(f"texto não achado no fluxo modelo: {old[:60]}")
        raw = raw.replace(old, new)
    for nid in [t["id"] for t in src]:  # new node ids, links kept
        raw = raw.replace(nid, str(uuid.uuid4()))
    tpl = json.loads(raw)
    if test_to:  # test copy: alerts by email to the tester only, no Meta event, no text to Fareed
        drop = {t["id"] for t in tpl if t["type"] == "facebook_conversion_api" or
                (t["type"] == "internal_notification" and t["attributes"].get("type") == "sms")}
        for t in tpl:
            if t["type"] == "internal_notification" and t["attributes"].get("type") == "email":
                t["attributes"]["email"]["to"] = test_to
        by = {t["id"]: t for t in tpl}
        for d in drop:
            node = by[d]
            prev = next((t for t in tpl if t.get("next") == d), None)
            nxt = node.get("next")
            if prev:
                prev["next"] = nxt
            if nxt:
                by[nxt]["parentKey"] = node["parentKey"]
        tpl = [t for t in tpl if t["id"] not in drop]
    return tpl


def build_form(fd: dict) -> dict:
    fd = copy.deepcopy(fd)
    for x in fd["form"]["fields"]:
        if x.get("tag") == "header":
            x["label"] = x["label"].replace("GET YOUR SERVICE QUOTE", "BOOK YOUR WINTER INSPECTION")
        if x.get("tag") == "button":
            x["label"] = x["label"].replace("GET MY FREE QUOTE", "BOOK YOUR INSPECTION")
    return keep_redirect(fd)


def create_flow(a: Agency, name: str, parent: str | None, tpl: list[dict], form_id: str | None) -> str:
    res = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": name, "parentId": parent, "status": "draft"})
    wid = res.get("id") or res.get("_id")
    body = {"name": name, "version": 1, "status": "draft", "parentId": parent, "allowMultiple": True,
            "workflowData": {"templates": tpl}}
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body=body)
    if form_id:
        add_trigger(a, wid, form_id, tpl[0]["id"])
    live = a.workflow(LOC, wid)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={
        "name": name, "version": live.get("version", 1), "status": "published", "parentId": parent, "allowMultiple": True,
        "workflowData": {"templates": live["workflowData"]["templates"]}})
    return wid


def add_trigger(a: Agency, wid: str, form_id: str, first: str) -> None:
    trig = {"type": "form_submission", "name": "Form Submitted", "masterType": "highlevel", "schedule_config": {},
            "conditions": [{"operator": "is-any-of", "field": "form.id", "value": [form_id], "title": "Form is", "type": "string"}],
            "workflowId": wid, "workflow_id": wid, "location_id": LOC,
            "actions": [{"workflow_id": wid, "type": "add_to_workflow"}], "targetActionId": first}
    t = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=trig)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={**trig, "id": t["id"]})


def drop_flow(a: Agency, wid: str) -> None:
    live = a.workflow(LOC, wid)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": live["name"], "version": live.get("version", 1),
                                                         "status": "draft", "workflowData": {"templates": live["workflowData"]["templates"]}})
    a.call("DELETE", BACKEND, f"/workflow/{LOC}/{wid}")


def booked_schedule(a: Agency, apply: bool) -> None:
    w = a.workflow(LOC, BOOKED)
    node = next(t for t in w["workflowData"]["templates"] if t["name"] == "Meta Ads weekly lead?")
    seg = node["attributes"]["branches"][0]["segments"][0]
    have = [c["conditionValue"] for c in seg["conditions"]]
    if [TAG] in have:
        print("   Appointment Booked: condição winter já existe")
        return
    print(f"   Appointment Booked: segmento {seg['operator']} {have} + [{TAG!r}]")
    if not apply:
        return
    if seg["operator"] != "or":
        sys.exit("segmento não é OR: revisar à mão")
    (BDIR / f"wf-{BOOKED}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(w))
    c = copy.deepcopy(seg["conditions"][0])
    c.update(conditionValue=[TAG], __conditionId=str(uuid.uuid4()))
    seg["conditions"].append(c)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{BOOKED}", body={
        "name": w["name"], "version": w.get("version", 1), "status": w["status"], "parentId": w.get("parentId"),
        "allowMultiple": w.get("allowMultiple"), "workflowData": {"templates": w["workflowData"]["templates"]}})
    time.sleep(4)
    got = a.workflow(LOC, BOOKED)
    n = next(t for t in got["workflowData"]["templates"] if t["name"] == "Meta Ads weekly lead?")
    vals = [c["conditionValue"] for c in n["attributes"]["branches"][0]["segments"][0]["conditions"]]
    print(f"   {'✓' if [TAG] in vals and got['status'] == 'published' else '✗ VERIFICAR'} Appointment Booked: {vals}")


def test(a: Agency, src: list[dict], folder: str | None, to: str) -> int:
    stamp, bad = int(time.time()), 0
    wid = create_flow(a, f"ZZ TEST {FLOW}", folder, clone_flow(src, to), None)
    made = {}
    for case, extra in (("new", {}), ("customer", {"tags": ["existing customer"]}), ("spam", {"tags": ["spam"]})):
        made[case] = a.call("POST", SERVICES, "/contacts/", body={
            "locationId": LOC, "firstName": "ZZ Test", "lastName": f"winter {case}", "postalCode": "75034",
            "email": to.replace("@", f"+nx-winter-{case}-{stamp}@"), "address1": "1 Test St", "city": "Frisco", **extra})["contact"]["id"]
    time.sleep(3)
    for cid in made.values():
        a.call("POST", SERVICES, f"/contacts/{cid}/workflow/{wid}", body={})
    time.sleep(45)
    a.call("POST", SERVICES, f"/contacts/{made['new']}/workflow/{wid}", body={})  # same form again within 24 h
    time.sleep(45)
    want = {"new": ({TAG, "meta ads", "facebook ads", "new lead", RECENT}, 1),
            "customer": ({TAG, "meta ads", "facebook ads"}, 0), "spam": (set(), 0)}
    for case, cid in made.items():
        c = a.call("GET", SERVICES, f"/contacts/{cid}")["contact"]
        opps = a.call("GET", SERVICES, "/opportunities/search", params={"location_id": LOC, "contact_id": cid}).get("opportunities", [])
        tg = set(c.get("tags", []))
        exp, cards = want[case]
        ok = exp <= tg and len(opps) == cards and (case != "spam" or TAG not in tg) and \
            all(o.get("source") == "Meta Ads LP - Winter Inspection" and float(o.get("monetaryValue") or 0) == 99 for o in opps)
        bad += not ok
        print(f"   {'✓' if ok else '✗'} {case}: tags {sorted(tg)} · cards {[(o.get('source'), o.get('monetaryValue')) for o in opps]}")
    for cid in made.values():
        for o in a.call("GET", SERVICES, "/opportunities/search", params={"location_id": LOC, "contact_id": cid}).get("opportunities", []):
            a.call("DELETE", SERVICES, f"/opportunities/{o['id']}")
        a.call("DELETE", SERVICES, f"/contacts/{cid}")
    drop_flow(a, wid)
    # internal e-mail notices create a contact with the recipient's address (CLAUDE.md, 3/12)
    for c in a.call("GET", SERVICES, "/contacts/", params={"locationId": LOC, "query": to}).get("contacts", []):
        if (c.get("email") or "").lower() == to.lower() and not c.get("tags"):
            a.call("DELETE", SERVICES, f"/contacts/{c['id']}")
            print(f"   contato {to} criado pelo aviso apagado")
    print(f"   limpo; alertas e confirmações em {to} (esperado: new 1 alerta, customer 1 'existing customer', spam 0)")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["plan", "test", "apply"])
    ap.add_argument("--to")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    if a.location(LOC)["name"] != "NORTEX POOLS":
        sys.exit("sub-conta errada")
    BDIR.mkdir(parents=True, exist_ok=True)
    src_wf = a.workflow(LOC, WEEKLY_FLOW)
    src, folder = src_wf["workflowData"]["templates"], src_wf.get("parentId")
    forms = {f["name"]: f.get("_id") or f.get("id") for f in a.forms(LOC)}
    flows = {w["name"]: w["id"] for w in a.workflows(LOC)}
    _, wfd = latest_form_data(a, WEEKLY_FORM)
    fd = build_form(wfd)
    tpl = clone_flow(src)
    if args.mode == "plan":
        print(f"form {FORM}: {'existe' if FORM in forms else 'cria'} → {fd['form']['formAction']['redirect_url']}")
        print("   campos:", " · ".join(re.sub("<[^>]+>", "", x.get("label") or "") for x in fd["form"]["fields"]))
        print(f"fluxo {FLOW}: {'existe' if FLOW in flows else 'cria'} ({len(tpl)} passos, refs {refs_ok(tpl)})")
        booked_schedule(a, False)
        return 0
    for t in ("facebook ads", TAG, RECENT, "meta ads", "new lead"):
        try:
            a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": t})
        except Exception:  # noqa: BLE001 — already exists
            pass
    if args.mode == "test":
        if not args.to:
            ap.error("--to")
        return test(a, src, folder, args.to)
    if FORM in forms:
        fid = forms[FORM]
        print(f"   form já existe ({fid})")
    else:
        res = a.call("POST", BACKEND, "/forms/", body={"name": FORM, "locationId": LOC, "formData": fd})
        fid = (res.get("form") or res).get("_id") or (res.get("form") or res).get("id")
        for wait in (5, 30, 60, 120, 240):  # a new form answers 404 to updates for a few minutes; create drops redirect_url
            time.sleep(wait)
            try:
                a.call("POST", BACKEND, f"/forms/{fid}", body={"name": FORM, "formData": fd})
                break
            except Exception:  # noqa: BLE001
                pass
        _, got = latest_form_data(a, fid)
        fa = got["form"]["formAction"]
        print(f"   {'✓' if fa.get('redirect_url') and fa.get('redirectUrl') else '✗ VERIFICAR'} form {FORM}: {fid} → {fa.get('redirect_url')}")
    if FLOW in flows:
        print(f"   {FLOW}: já existe")
    else:
        wid = create_flow(a, FLOW, folder, tpl, fid)
        time.sleep(4)
        got = a.workflow(LOC, wid)
        trs = [x for x in a.triggers(LOC, wid) if not x.get("deleted")]
        ok = got["status"] == "published" and len(got["workflowData"]["templates"]) == len(tpl) and \
            refs_ok(got["workflowData"]["templates"]) and len(trs) == 1 and trs[0].get("active") and \
            trs[0]["conditions"][0]["value"] == [fid]
        print(f"   {'✓' if ok else '✗ VERIFICAR'} {FLOW}: {got['status']} · {len(tpl)} passos · form {fid} · {wid}")
    booked_schedule(a, True)
    print(f"   form: https://link.nortexpools.com/widget/form/{fid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
