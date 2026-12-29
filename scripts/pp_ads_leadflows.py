#!/usr/bin/env python3
"""Google Ads Lead Form (+ SMS asset) → CRM, per account (Val 30/11: Corolla 86bcp75bk, Clear Pool 86bc6vvha).

    python3 scripts/pp_ads_leadflows.py <corolla|clearpool|poolshack> plan
    python3 scripts/pp_ads_leadflows.py <corolla|clearpool|poolshack> test --to pedro@poolprofits.com
    python3 scripts/pp_ads_leadflows.py <corolla|clearpool|poolshack> apply

Same shape as `bv_ads_launch.py` (Bonneville 19/11), parameterized:
- "Google Ads Lead Form - New Lead": Google Lead Form Submitted (adAccountId of the account) → spam/DND or already in the
  last 24 h → nothing; current customer → tags + alerts marked EXISTING CUSTOMER (no card, no auto text); new lead →
  tags google ads / google ads lead form / new lead / adwords, card in New Lead (source "Google Ads Lead Form"), SMS +
  e-mail alert to the owner, confirmation SMS + e-mail to the lead. Contact already tagged "new lead" (card from another
  source) → source tags (+ alert on the lead form) only, so "Create Or Update Opportunity" never pulls a card back. No Google Ads conversion step (Google already counts
  lead form submits; the WON upload comes from "Won -> Google Ads" through the gclid).
- "Google Ads SMS - New Lead" (only where `sms` is set): a text to the Google Ads line → tags google ads / google ads sms /
  new lead / adwords + card in New Lead (the owner's alert is the live "Inbound SMS - Notify Owner").
test: ZZ TEST copies (alerts only to --to, no text to the owner or the lead), ZZ TEST contacts enrolled by API, checks,
everything deleted. GET + backup is not needed: only new workflows are created.
"""
from __future__ import annotations

import argparse
import sys
import time

from _common import load_dotenv
import pd_lwr_google_leads as lwr
import ps_ads_forms as ps
from ps_ads_forms import P, cond, if_else, outline, tags, wait_day
from pp_source_tags import refs_ok

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

ACCOUNTS = {
    "corolla": {
        "loc": "hhXkAONzl78btBsxb35f", "name": "Corolla Pool", "brand": "Corolla Pool & Spa",
        "owner": ("Josh", "mPuuGVtHd5vAorQFrlSA", "josh@corollapoolandspa.com"),
        "pipeline": "iAP5erFELQWSNZMUT16t", "new_lead": "389e325c-55a1-4a1d-92fc-1a382b248af3", "value": "",
        "page_field": "C8FHJiclEAuknupWu4on", "folder_of": "Google Ads LP - Weekly",
        "customer": ["current customer", "existing customer", "recurring customer"],
        "sms": "+12526002066",
    },
    "clearpool": {
        "loc": "ghUi89uCpNyNunNpbtAt", "name": "Clear Pool Solutions", "brand": "Clear Pool Solutions",
        "owner": ("Derek", "zUhz5NEJu5i2WSMQBl1S", "tucson@clearpoolsolutions.com"),
        "pipeline": "3efxD12t1FgWeOkp11yA", "new_lead": "4d1e5764-5961-496a-b0ae-73bb36d62bf8", "value": "2160.00",
        "page_field": None, "folder_of": "AdWords Form - New Lead",
        "customer": ["current customer", "existing customer"],
        "sms": None,  # "AdWords SMS - New Lead" already live on 520-777-1392
    },
    # Val 29/12: Google Ads SMS to the Repairs line came in with no tag. Lead form flow is ps_lead_form.py (live): SMS only.
    "poolshack": {
        "loc": "3CozZ1NfujYWEPIYgzx0", "name": "The Pool Shack", "brand": "The Pool Shack",
        "owner": ("Rob", "aLOlBW4qUvVVf1GOopah", "thepoolshackaz@gmail.com"),
        "pipeline": "YAWctFyQuPj6SncrCYJL", "new_lead": "f682f58d-ae36-436b-99bd-9d116e5a3a63", "value": "",
        "page_field": None, "folder_of": "Google Ads LP - Weekly",
        "customer": ["existing customer", "recurring customer", "won"],
        "sms": ["+14804181231", "+14805683370"], "keys": ["sms"],  # Ads lines Weekly / Repairs (ps_ads_lines.py)
    },
}
SPAM = ["spam", "spam likely", "dnd"]
FLOWS = {
    "form": {"flow": "Google Ads Lead Form - New Lead", "source": "Google Ads Lead Form", "recent": "google ads lead form 24h",
             "tags": ["google ads", "google ads lead form", "new lead", "adwords"]},
    "sms": {"flow": "Google Ads SMS - New Lead", "source": "Google Ads - SMS", "recent": "google ads sms 24h",
            "tags": ["google ads", "google ads sms", "new lead", "adwords"]},
}
C: dict = {}


def setup(key: str) -> None:
    C.update(ACCOUNTS[key])
    lwr.LOC = ps.LOC = C["loc"]


def card(f: dict) -> tuple[str, str, dict]:
    return ("create_opportunity", "Card in New Lead", {
        "fields": [], "type": "create_opportunity", "pipeline_id": C["pipeline"], "pipeline_stage_id": C["new_lead"],
        "opportunity_name": "{{contact.name}}", "opportunity_source": f["source"], "monetary_value": C["value"],
        "opportunity_status": "open"})


def alerts(customer: bool, test_to: str | None) -> list[tuple[str, str, dict]]:
    who, uid, mail = C["owner"]
    title = "🚨 NEW GOOGLE ADS LEAD - LEAD FORM 🚨" + (" (EXISTING CUSTOMER)" if customer else "")
    rows = [("Name", "{{contact.name}}"), ("Phone", "{{contact.phone}}"), ("Email", "{{contact.email}}"),
            ("ZIP", "{{contact.postal_code}}"), ("Source", "Google Ads lead form")]
    html = P.format("New lead from the Google Ads lead form" + (" <b>(existing customer)</b>" if customer else "") + ":") + \
        "".join(P.format(f"<b>{k}:</b> {v}") for k, v in rows)
    subject = "🚨 New Google Ads lead (Lead Form): {{contact.name}}"
    if test_to:
        return [("internal_notification", "Email tester", {"type": "email", "email": {
            "userType": "custom_email", "to": test_to, "subject": "ZZ TEST " + subject, "html": html}})]
    return [("internal_notification", f"Text {who}", {"type": "sms", "sms": {
                "body": title + "\n\n" + "\n".join(f"{k}: {v}" for k, v in rows), "userType": "user",
                "selectedUser": [uid], "attachments": []}}),
            ("internal_notification", f"Email {who}", {"type": "email", "email": {
                "userType": "custom_email", "to": mail, "subject": subject, "html": html}})]


def confirm() -> list[tuple[str, str, dict]]:
    b = C["brand"]
    text = (f"Hi {{{{contact.first_name}}}}, thanks for requesting a quote from {b}! We received your info and will reach "
            "out shortly. Questions? Call or text {{custom_values.a2p_verification_number}}. Reply STOP to opt out.")
    html = "".join(P.format(x) for x in (
        "Hi {{contact.first_name}},",
        f"Thanks for reaching out to {b}. We received your request and will contact you shortly to go over your pool "
        "and your quote.",
        "If you need us sooner, call or text us at {{custom_values.a2p_verification_number}}.",
        f"Thank you,<br>{b}"))
    return [("sms", "Confirmation text", {"body": text, "attachments": []}),
            ("email", "Confirmation email", {"subject": "We received your request", "html": html,
                                             "from_name": "{{custom_values.friendly_business_name}}", "from_email": "",
                                             "attachments": []})]


def page_field() -> list[tuple[str, str, dict]]:
    if not C["page_field"]:
        return []
    return [("update_contact_field", "Set Landing Page", {
        "type": "update_contact_field", "actionType": "update_field_data",
        "fields": [{"field": C["page_field"], "value": "Google Ads Lead Form", "title": "Landing Page", "type": "text",
                    "date": ""}]})]


def build(key: str, test_to: str | None = None) -> list[dict]:
    f = FLOWS[key]
    release = [wait_day(), ("remove_contact_tag", "Remove 24 h tag", {"type": "remove_contact_tag", "tags": [f["recent"]]})]
    if key == "form":
        lead = [tags([*f["tags"], f["recent"]]), *page_field(), card(f), *alerts(False, test_to),
                *([] if test_to else confirm()), *release]
        customer = [tags([*f["tags"][:2], f["recent"]]), *page_field(), *alerts(True, test_to), *release]
        known = [tags([*f["tags"], f["recent"]]), *page_field(), *alerts(False, test_to), *release]
    else:
        lead = [tags([*f["tags"], f["recent"]]), card(f), *release]
        customer = []
        known = [tags([*f["tags"], f["recent"]]), *release]
    nodes, _ = if_else("Route the lead", [
        ("Spam / DND", [cond("tags", "index-of-true", [t]) for t in SPAM], []),
        ("Sent in the last 24 h", [cond("tags", "index-of-true", [f["recent"]])], []),
        ("Current customer", [cond("tags", "index-of-true", [t]) for t in C["customer"]], customer),
        ("Already in the pipeline", [cond("tags", "index-of-true", ["new lead"])], known),
    ], "New lead", lead)
    return nodes


def trigger(key: str, wid: str, first: str, loc: dict) -> dict:
    if key == "sms":
        conds = [{"operator": "==", "field": "message.type", "value": 2, "title": "Reply channel", "type": "select"},
                 {"operator": "contains-any", "field": "inbound_number", "value": C["sms"] if isinstance(C["sms"], list) else [C["sms"]],
                  "title": "In phone number",
                  "type": "multiselect", "id": "inbound-twilio-number"}]
        kind, name, master = "customer_reply", "Customer Replied", "highlevel"
    else:
        conds = [{"field": "adAccountId", "operator": "==", "value": loc["googleAdwordsId"], "id": "adAccountId",
                  "type": "select"}] if loc.get("googleAdwordsId") else []
        kind, name, master = "google_lead_form_submitted", "Google Lead Form Submitted", "internal"
    return {"type": kind, "name": name, "masterType": master, "schedule_config": {}, "conditions": conds,
            "workflowId": wid, "workflow_id": wid, "location_id": C["loc"],
            "actions": [{"workflow_id": wid, "type": "add_to_workflow"}], "targetActionId": first}


def first_id(tpl: list[dict]) -> str:
    return next(s["id"] for s in tpl if not s.get("parentKey") and not s.get("parent"))


def check(a: Agency, wid: str, name: str) -> bool:
    got = a.workflow(C["loc"], wid)
    trs = [x for x in a.triggers(C["loc"], wid) if not x.get("deleted")]
    ok = got["status"] == "published" and refs_ok(got["workflowData"]["templates"]) and bool(trs) and \
        all(t.get("active") for t in trs)
    print(f"   {'✓' if ok else '✗ VERIFICAR'} {name}: {got['status']} · gatilhos "
          f"{[(t['type'], t.get('conditions')) for t in trs]}")
    return ok


def keys() -> list[str]:
    return C.get("keys") or (["form", "sms"] if C["sms"] else ["form"])


def test(a: Agency, folder: str | None, to: str) -> int:
    stamp, bad, loc = int(time.time()), 0, C["loc"]
    cases = {k: [("new", []), ("customer", [C["customer"][0]]), ("spam", ["spam"]), ("known", ["new lead"])]
             for k in ("form", "sms")}
    for key in keys():
        f = FLOWS[key]
        wid = lwr.create(a, f"ZZ TEST {f['flow']}", folder, build(key, to))
        lwr.set_status(a, wid, "published")
        made = {}
        for case, extra in cases[key]:
            body = {"locationId": loc, "firstName": "ZZ Test", "lastName": f"{key} {case}", "tags": ["zz test", *extra],
                    "email": to.replace("@", f"+{key}-{case}-{stamp}@")}
            made[case] = a.call("POST", SERVICES, "/contacts/", body=body)["contact"]["id"]
        time.sleep(3)
        for cid in made.values():
            a.call("POST", SERVICES, f"/contacts/{cid}/workflow/{wid}", body={})
        time.sleep(30)
        a.call("POST", SERVICES, f"/contacts/{made['new']}/workflow/{wid}", body={})  # repeat within 24 h
        time.sleep(30)
        for case, cid in made.items():
            tg = set(a.call("GET", SERVICES, f"/contacts/{cid}")["contact"].get("tags") or [])
            opps = a.call("GET", SERVICES, "/opportunities/search",
                          params={"location_id": loc, "contact_id": cid}).get("opportunities", [])
            if case == "spam":
                ok = not (tg & set(f["tags"])) and not opps
            elif case == "known":
                ok = set(f["tags"]) <= tg and not opps
            elif case == "customer":
                ok = (("google ads lead form" in tg) if key == "form" else not (tg & set(f["tags"]))) and not opps
            else:
                ok = set(f["tags"]) <= tg and f["recent"] in tg and len(opps) == 1 and \
                    all(o.get("source") == f["source"] and o.get("pipelineStageId") == C["new_lead"] for o in opps)
            bad += not ok
            print(f"   {'✓' if ok else '✗'} {key}/{case}: tags {sorted(tg)} · cards {[o.get('source') for o in opps]}")
            for o in opps:
                a.call("DELETE", SERVICES, f"/opportunities/{o['id']}")
            a.call("DELETE", SERVICES, f"/contacts/{cid}")
        lwr.set_status(a, wid, "draft")
        a.call("DELETE", BACKEND, f"/workflow/{loc}/{wid}")
    print(f"   limpo. Esperado em {to}: 3 e-mails ZZ TEST do lead form (novo, cliente, já no pipeline), 0 do spam/repetição.")
    return 1 if bad else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("account", choices=sorted(ACCOUNTS))
    parser.add_argument("mode", choices=["plan", "test", "apply"])
    parser.add_argument("--to")
    args = parser.parse_args()
    load_dotenv()
    setup(args.account)
    a = Agency()
    loc = a.location(C["loc"])
    loc = loc.get("location", loc)
    if not loc["name"].startswith(C["name"]):
        sys.exit(f"sub-conta errada: {loc['name']}")
    print(f"   {loc['name']} · Google Ads {loc.get('googleAdwordsId')} · linha SMS {C['sms']}")
    flows = {w["name"]: w["id"] for w in a.workflows(C["loc"])}
    folder = a.workflow(C["loc"], flows[C["folder_of"]]).get("parentId")
    if args.mode != "plan":
        for t in {t for k in keys() for t in [*FLOWS[k]["tags"], FLOWS[k]["recent"]]} | {"zz test"}:
            try:
                a.call("POST", BACKEND, f"/workflow/{C['loc']}/tags/create", body={"tag": t})
            except Exception:  # noqa: BLE001 — already exists
                pass
    if args.mode == "test":
        return test(a, folder, args.to)
    bad = 0
    for key in keys():
        f = FLOWS[key]
        if f["flow"] in flows:
            print(f"   {f['flow']}: já existe ({flows[f['flow']]})")
            continue
        tpl = build(key)
        if args.mode == "plan":
            print(f"   {f['flow']}: cria\n{outline(tpl)}")
            continue
        wid = lwr.create(a, f["flow"], folder, tpl)
        body = trigger(key, wid, first_id(tpl), loc)
        t = a.call("POST", BACKEND, f"/workflow/{C['loc']}/trigger", body=body)
        a.call("PUT", BACKEND, f"/workflow/{C['loc']}/trigger/{t['id']}", body={**body, "id": t["id"]})
        lwr.set_status(a, wid, "published")
        bad += not check(a, wid, f["flow"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
