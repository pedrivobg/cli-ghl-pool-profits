#!/usr/bin/env python3
"""Bonneville: Meta Ads call line +1 385-332-8354 (Val, ClickUp 1k5hqkfj51e; bought 29/12 with Pedro's OK, forwards to Justin).

    python3 scripts/bn_meta_call.py plan | test --to pedro@poolprofits.com | apply

"Meta Ads Call - Answered" and "Meta Ads Call - Missed": inbound call on the line → spam/DND or same alert in the last
24 h → nothing; current customer → tags + SMS and e-mail to Justin marked existing customer; new lead → tags, SMS + e-mail
to Justin, then after 1 minute the card gets source "Meta Ads - Phone Call" (the generic Answered/Missed flows open an
"Inbound Call" card for every line; Create Opportunity updates that card instead of adding a second one).
Google Ads flows, lines and the generic call flows are not touched.
"""
from __future__ import annotations

import argparse
import sys
import time

import bv_ads_launch as b
from _common import load_dotenv
from ps_ads_forms import P, cond, if_else, outline, tags, wait_day

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC, LINE, SOURCE = b.LOC, "+13853328354", "Meta Ads - Phone Call"
b.LINE = LINE
FLOWS = {"answered": ("Meta Ads Call - Answered", ["completed"], "ANSWERED CALL"),
         "missed": ("Meta Ads Call - Missed", ["busy", "canceled", "voicemail", "no-answer"], "MISSED CALL")}
BASE = ["meta ads", "meta ads call"]


def build(key: str, to: str | None = None) -> list[dict]:
    recent, label = f"meta ads {key} 24h", FLOWS[key][2]

    def alerts(customer: bool) -> list:
        ext = " (EXISTING CUSTOMER)" if customer else ""
        rows = [("Name", "{{contact.name}}"), ("Phone", "{{contact.phone}}"), ("Source", "Meta Ads (Facebook / Instagram)")]
        tip = "Call them back as soon as you can." if key == "missed" else "Details are in the Pool Profits app."
        subject = f"New Meta Ads lead - {key} call{ext}: {{{{contact.name}}}}"
        html = P.format(f"<b>{label.capitalize()} on the Meta Ads line{ext.lower()}</b>") + "".join(
            P.format(f"<b>{k}:</b> {v}") for k, v in rows) + P.format(tip)
        mail = ("internal_notification", "Email Justin", {"type": "email", "email": {
            "userType": "custom_email", "to": to or b.JUSTIN_EMAIL, "subject": ("ZZ TEST " if to else "🚨 ") + subject, "html": html}})
        text = ("internal_notification", "Text Justin", {"type": "sms", "sms": {
            "body": f"🚨 NEW META ADS LEAD - {label} 🚨{ext}\n\n" + "\n".join(f"{k}: {v}" for k, v in rows) + f"\n\n{tip}",
            "userType": "user", "selectedUser": [b.JUSTIN], "attachments": []}})
        return [mail] if to else [text, mail]

    rel = [wait_day(), ("remove_contact_tag", "Remove 24 h tag", {"type": "remove_contact_tag", "tags": [recent]})]
    minute = ("wait", "Wait 1 minute", {**wait_day()[2], "startAfter": {"type": "minutes", "value": 1, "when": "after"}, "name": "Wait 1 minute"})
    nodes, _ = if_else("Route the lead", [
        ("Spam / DND", [cond("tags", "index-of-true", [t]) for t in b.SPAM], []),
        ("Sent in the last 24 h", [cond("tags", "index-of-true", [recent])], []),
        ("Current customer", [cond("tags", "index-of-true", [t]) for t in b.CUSTOMER], [tags([*BASE, recent]), *alerts(True), *rel]),
    ], "New lead", [tags([*BASE, "new lead", recent]), *alerts(False), minute, b.card({"source": SOURCE}), *rel])
    return nodes


def trigger(key: str, wid: str, first: str) -> dict:
    t = b.trigger("call", wid, first, {})
    t["conditions"].append({"operator": "contains-any", "field": "call_status", "value": FLOWS[key][1], "title": "Call status", "type": "multiselect"})
    return t


def test(a: Agency, folder: str, to: str) -> int:
    stamp, made, wids, bad = int(time.time()), {}, {}, 0
    try:
        for key, (name, _, _) in FLOWS.items():
            wids[key] = b.lwr.create(a, f"ZZ TEST {name}", folder, build(key, to))
            b.set_status(a, wids[key], "published")
            for case, extra in (("new", []), ("card", []), ("customer", ["current customer"]), ("spam", ["spam"])):
                cid = a.call("POST", SERVICES, "/contacts/", body={
                    "locationId": LOC, "firstName": "ZZ Test", "lastName": f"meta {key} {case}", "tags": ["zz test", *extra],
                    "email": to.replace("@", f"+bnm-{key}-{case}-{stamp}@")})["contact"]["id"]
                made[key, case] = cid
                if case == "card":  # what the generic call flow leaves behind
                    a.call("POST", SERVICES, "/opportunities/", body={
                        "locationId": LOC, "contactId": cid, "pipelineId": b.PIPELINE, "pipelineStageId": b.NEW_LEAD,
                        "name": "ZZ Test", "status": "open", "source": "Inbound Call"})
        time.sleep(3)
        for (key, _), cid in made.items():
            a.call("POST", SERVICES, f"/contacts/{cid}/workflow/{wids[key]}", body={})
        time.sleep(95)
        for (key, case), cid in made.items():
            tg = set(a.call("GET", SERVICES, f"/contacts/{cid}")["contact"].get("tags") or [])
            opps = a.call("GET", SERVICES, "/opportunities/search", params={"location_id": LOC, "contact_id": cid}).get("opportunities", [])
            src = [(o.get("source"), o.get("pipelineStageId") == b.NEW_LEAD) for o in opps]
            ok = (not tg & set(BASE) and not opps) if case == "spam" else (set(BASE) <= tg and not opps) if case == "customer" \
                else ({*BASE, "new lead"} <= tg and src == [(SOURCE, True)])
            bad += not ok
            print(f"   {'✓' if ok else '✗'} {key}/{case}: {sorted(tg)} · {src}")
    finally:
        for cid in made.values():
            for o in a.call("GET", SERVICES, "/opportunities/search", params={"location_id": LOC, "contact_id": cid}).get("opportunities", []):
                a.call("DELETE", SERVICES, f"/opportunities/{o['id']}")
            a.call("DELETE", SERVICES, f"/contacts/{cid}")
        for wid in wids.values():
            b.set_status(a, wid, "draft")
            a.call("DELETE", BACKEND, f"/workflow/{LOC}/{wid}")
        for c in a.call("POST", SERVICES, "/contacts/search", body={"locationId": LOC, "pageLimit": 5, "filters": [
                {"field": "email", "operator": "eq", "value": to}]}).get("contacts", []):
            if not c.get("tags"):
                a.call("DELETE", SERVICES, f"/contacts/{c['id']}")
        print("   limpo")
    return 1 if bad else 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["plan", "test", "apply"])
    p.add_argument("--to")
    args = p.parse_args()
    load_dotenv()
    a = Agency()
    if not a.location(LOC)["name"].startswith("Bonneville"):
        sys.exit("sub-conta errada")
    flows = {w["name"]: w["id"] for w in a.workflows(LOC)}
    folder = a.workflow(LOC, flows[b.FOLDER_OF]).get("parentId")
    if args.mode == "plan":
        for key in FLOWS:
            print(f"   {FLOWS[key][0]}\n{outline(build(key))}")
        return 0
    for t in {*BASE, "new lead", "zz test", *(f"meta ads {k} 24h" for k in FLOWS)}:
        try:
            a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": t})
        except Exception:  # noqa: BLE001 — already exists
            pass
    if args.mode == "test":
        return test(a, folder, args.to)
    bad = 0
    for key, (name, _, _) in FLOWS.items():
        if name in flows:
            print(f"   {name}: já existe")
            continue
        tpl = build(key)
        wid = b.lwr.create(a, name, folder, tpl)
        body = trigger(key, wid, b.first_id(tpl))
        t = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=body)
        a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={**body, "id": t["id"]})
        b.set_status(a, wid, "published")
        bad += not b.check(a, wid, name)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
