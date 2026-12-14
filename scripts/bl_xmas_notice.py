#!/usr/bin/env python3
"""Blue Lagoon: one-time holiday heads-up SMS to the customer list, Thu 12/17/2026 10:00 AM Arizona (Caila, Basecamp
10598566429, 14/12 21:20 UTC: "please schedule the text to go out 12/17 at 10am"). Same pattern as pp_sms_campaign.py.

    python3 scripts/bl_xmas_notice.py setup             # draft workflow (tag trigger → wait Thu 10:00 → drip → SMS → sent tag)
    python3 scripts/bl_xmas_notice.py test              # publish + ZZ TEST contact: must stay parked in the wait (no sent tag)
    python3 scripts/bl_xmas_notice.py launch --confirm  # tag the audience (phone, no DND) → SMS goes out Thursday 10:00
    python3 scripts/bl_xmas_notice.py check

Audience: tag "customer list 121426" (Caila's spreadsheet, imported 14/12). Replies land in "Inbound SMS - Notify Owner".
The wait window holds everyone until Thursday (GHL day 4) 10:00-10:30 in the account time zone (US/Arizona); the drip
releases DRIP[0] every DRIP[1] minutes from 10:00.
"""
from __future__ import annotations

import argparse
import json
import time

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency  # noqa: E402
from pp_sms_campaign import chain, make, step  # noqa: E402

LOC = "JJnmzad1jSExS24aAOjq"
NAME = "Holiday Heads-Up SMS - Customers 12/17"
AUDIENCE = "customer list 121426"
CAMPAIGN_TAG = "xmas notice 2026"
SENT_TAG = "xmas notice sent"
SEND_DAY = 4  # GHL window days: Sunday = 0 → Thursday
WINDOW = ("10:00", "10:30")
DRIP = (25, 3)
TEXT = ("Hi {{contact.first_name}}, this is Blue Lagoon Pool Management. Just a heads-up: our office will be closed for "
        "the holidays Dec 21-27 and reopens Monday, Dec 28. For emergencies, please email bluelagoonpm@gmail.com. "
        "Happy holidays!")
TEST_NAME = ("ZZ TEST", "Xmas Notice")
TEST_PHONE = "+15055550142"
BDIR = ROOT / "backup" / "blue-lagoon-pool-management"


def steps() -> list[dict]:
    wait = step("Wait until Thu 12/17 10am", "wait", {
        "type": "time", "startAfter": {"type": "minutes", "value": 1, "when": "after"}, "name": "Wait until Thu 10am",
        "cat": "", "isHybridAction": True, "hybridActionType": "wait", "convertToMultipath": False, "transitions": [],
        "window": {"condition": "when", "days": [SEND_DAY], "start": WINDOW[0], "end": WINDOW[1]},
        "windowCondition": {"field": "", "operator": "", "value": ""}})
    drip = step(f"Drip Mode - {DRIP[0]} every {DRIP[1]} min", "drip", {
        "batchSize": DRIP[0], "interval": {"timeUnit": "minutes", "value": DRIP[1]}, "type": "drip"})
    sms = step("Holiday heads-up SMS", "sms", {"body": TEXT, "attachments": []})
    sent = step("Add Tag sent", "add_contact_tag", {"tags": [SENT_TAG], "type": "add_contact_tag"})
    return chain([wait, drip, sms, sent])


def audience(a: Agency) -> list[dict]:
    out, page = [], 1
    while True:
        r = a.call("POST", SERVICES, "/contacts/search", body={
            "locationId": LOC, "pageLimit": 100, "page": page,
            "filters": [{"field": "tags", "operator": "contains", "value": AUDIENCE}]})
        out += r.get("contacts", [])
        if len(r.get("contacts", [])) < 100:
            return out
        page += 1


def find(a: Agency) -> dict | None:
    return next((w for w in a.workflows(LOC) if w["name"] == NAME), None)


def guard(a: Agency, wid: str) -> dict:
    d = a.workflow(LOC, wid)
    tpl = d["workflowData"]["templates"]
    w = tpl[0]["attributes"].get("window") or {}
    if tpl[0]["type"] != "wait" or w.get("days") != [SEND_DAY] or w.get("start") != WINDOW[0] or tpl[1]["type"] != "drip":
        raise SystemExit(f"{NAME} não começa com espera {WINDOW} dia {SEND_DAY} + drip — não envio")
    if next(s for s in tpl if s["type"] == "sms")["attributes"].get("body") != TEXT:
        raise SystemExit("texto do SMS diferente do aprovado")
    return d


def publish(a: Agency, d: dict) -> None:
    if d["status"] == "published":
        return
    BDIR.mkdir(parents=True, exist_ok=True)
    (BDIR / f"workflow-{d['_id'] if '_id' in d else d.get('id')}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(
        json.dumps(d, ensure_ascii=False))
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{d.get('_id') or d.get('id')}", body={
        "name": d["name"], "version": d.get("version", 1), "status": "published", "parentId": d.get("parentId"),
        "allowMultiple": False, "workflowData": d["workflowData"]})


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["setup", "test", "launch", "check"])
    p.add_argument("--confirm", action="store_true")
    args = p.parse_args()
    a = Agency()
    w = find(a)
    if args.mode == "setup":
        for tag in (CAMPAIGN_TAG, SENT_TAG):
            try:
                a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": tag})
            except Exception:  # noqa: BLE001 — already exists
                pass
        if w:
            print(f"   já existe: {w['id']}")
            return 0
        wid = make(a, LOC, NAME, None, steps(), {"type": "contact_tag", "name": "Contact Tag", "conditions": [
            {"operator": "index-of-true", "field": "tagsAdded", "value": CAMPAIGN_TAG, "title": "Tag added",
             "type": "select", "id": "tag-added"}]})
        time.sleep(3)
        guard(a, wid)
        print(f"   ✓ {NAME} (draft) {wid}\n{TEXT} ({len(TEXT)} caracteres)")
        return 0
    if not w:
        raise SystemExit("rode setup antes")
    wid = w["id"]
    if args.mode == "check":
        aud = audience(a)
        print(f"   {a.workflow(LOC, wid)['status']}; público {len(aud)}; com '{CAMPAIGN_TAG}': "
              f"{sum(CAMPAIGN_TAG in (c.get('tags') or []) for c in aud)}; enviados: "
              f"{sum(SENT_TAG in (c.get('tags') or []) for c in aud)}")
        return 0
    d = guard(a, wid)
    if args.mode == "test":
        publish(a, d)
        time.sleep(5)
        c = a.call("POST", SERVICES, "/contacts/", body={"locationId": LOC, "firstName": TEST_NAME[0],
                                                         "lastName": TEST_NAME[1], "phone": TEST_PHONE})["contact"]
        try:
            a.call("POST", SERVICES, f"/contacts/{c['id']}/tags", body={"tags": [CAMPAIGN_TAG]})
            time.sleep(150)
            tags = a.get(SERVICES, f"/contacts/{c['id']}")["contact"].get("tags") or []
            msgs = a.get(SERVICES, "/conversations/search", {"locationId": LOC, "contactId": c["id"]}).get("conversations", [])
            ok = SENT_TAG not in tags and not any(m.get("lastMessageDirection") == "outbound" for m in msgs)
            print(f"   {'✓' if ok else '✗ FALHOU'} contato teste após 150 s: tags {tags}, conversas {len(msgs)} "
                  "(esperado: parado na espera, sem SMS)")
        finally:
            a.call("DELETE", SERVICES, f"/contacts/{c['id']}")
            print("   contato teste apagado")
        return 0 if ok else 1
    if not args.confirm:
        raise SystemExit("launch envia SMS para o público na quinta — só com --confirm")
    publish(a, d)
    time.sleep(3)
    people = [c for c in audience(a) if c.get("phone") and not c.get("dnd")]
    for c in people:
        if CAMPAIGN_TAG not in (c.get("tags") or []):
            a.call("POST", SERVICES, f"/contacts/{c['id']}/tags", body={"tags": [CAMPAIGN_TAG]})
    print(f"   ✓ publicado; '{CAMPAIGN_TAG}' em {len(people)} contatos → SMS quinta {WINDOW[0]} (US/Arizona), "
          f"drip {DRIP[0]}/{DRIP[1]} min")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
