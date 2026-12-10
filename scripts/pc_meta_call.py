#!/usr/bin/env python3
"""Passion Pool Care: Meta Ads call line +1 629-249-7709 (Val, ClickUp 86bc6vqr9, 10/12).

Val bought the number ("Val's number", no forwarding) as the dedicated Meta Ads line. Same pattern as the ChatGPT Ads
line (pc_chatgpt_call.py, without the conversion flow):
1. forwarding → +1 615-624-7624 (the office, like every other Passion line);
2. "Meta Ads Call In - New Lead" = copy of the live "AdWords Call In - New Lead" (SMS to the office and Brad, e-mail to
   passionpoolcare@gmail.com and Brad, card in New Lead) with "NEW LEAD FROM META ADS", tags new lead / meta ads /
   meta ads call in, source "Meta Ads - Phone Call". Trigger: inbound call to the line.
Nothing existing changes (Google Ads line, AdWords flows, "Meta Ads Form - New Lead").

    python3 scripts/pc_meta_call.py plan
    python3 scripts/pc_meta_call.py test     # ZZ TEST copy, alerts → Pedro, everything deleted
    python3 scripts/pc_meta_call.py apply
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import pc_chatgpt_call as g
from _common import load_dotenv

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC = g.LOC
LINE, OFFICE = "+16292497709", "+16156247624"
g.LINE = LINE
g.NAME = NAME = "Meta Ads Call In - New Lead"
g.TAGS = TAGS = ["new lead", "meta ads", "meta ads call in"]
g.SOURCE = SOURCE = "Meta Ads - Phone Call"


def build(templates: list[dict], test: bool) -> list[dict]:
    raw = json.dumps(g.build_alerts(templates, test)).replace("CHATGPT ADS", "META ADS").replace("ChatGPT Ads", "Meta Ads")
    return json.loads(raw)


def line_state(a: Agency) -> dict:
    nums = a.call("GET", BACKEND, f"/phone-system/numbers/location/{LOC}")["numbers"]
    return next(n for n in nums if n["phoneNumber"] == LINE)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["plan", "test", "apply"])
    args = p.parse_args()
    load_dotenv()
    a = Agency()
    if "passion" not in a.location(LOC)["name"].lower():
        sys.exit("sub-conta errada")
    flows = {w["name"]: w["id"] for w in a.workflows(LOC)}
    base = a.workflow(LOC, flows[g.BASE])
    folder = base.get("parentId")
    ln = line_state(a)
    print(f"   linha {LINE} {ln.get('friendlyName')!r}: encaminha {ln.get('forwardingNumber') or '—'} → {OFFICE}")
    print(f"   {NAME}: {'existe' if NAME in flows else 'cria'}")
    if args.mode == "plan":
        return 0
    for t in TAGS:
        try:
            a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": t})
        except Exception:  # noqa: BLE001 — already exists
            pass
    if args.mode == "test":
        stamp = int(time.time())
        w1 = g.ps.create_flow(a, f"ZZ TEST {NAME}", folder, build(base["workflowData"]["templates"], True), False)
        g.publish(a, w1, f"ZZ TEST {NAME}", folder)
        cid = a.call("POST", SERVICES, "/contacts/", body={
            "locationId": LOC, "firstName": "ZZ Test", "lastName": "meta call", "phone": "+16155550143",
            "email": f"pedro+pc-metacall-{stamp}@poolprofits.com"})["contact"]["id"]
        time.sleep(3)
        a.call("POST", SERVICES, f"/contacts/{cid}/workflow/{w1}", body={})
        time.sleep(45)
        tg = set(a.call("GET", SERVICES, f"/contacts/{cid}")["contact"].get("tags") or [])
        opps = a.call("GET", SERVICES, "/opportunities/search", params={"location_id": LOC, "contact_id": cid}).get(
            "opportunities", [])
        ok_tags = set(TAGS) <= tg and "adwords" not in tg
        ok_card = any(o.get("source") == SOURCE for o in opps)
        print(f"   {'✓' if ok_tags else '✗'} tags {sorted(tg)}")
        print(f"   {'✓' if ok_card else '✗'} card {[(o.get('pipelineStageId'), o.get('source')) for o in opps]}")
        for o in opps:
            a.call("DELETE", SERVICES, f"/opportunities/{o['id']}")
        a.call("DELETE", SERVICES, f"/contacts/{cid}")
        g.ps.drop_flow(a, w1)
        print("   limpo (card, contato e fluxo ZZ TEST apagados)")
        return 0 if ok_tags and ok_card else 1
    g.BDIR.mkdir(parents=True, exist_ok=True)
    (g.BDIR / f"line-{LINE}-{int(time.time())}.json").write_text(json.dumps(ln, indent=1))
    if ln.get("forwardingNumber") != OFFICE:
        a.call("POST", BACKEND, f"/phone-system/twilio-accounts?locationId={LOC}",
               body={"number": LINE, "forwardingNumber": OFFICE})
        time.sleep(3)
        print(f"   encaminhamento: {line_state(a).get('forwardingNumber')}")
    if NAME not in flows:
        tpl = build(base["workflowData"]["templates"], False)
        wid = g.ps.create_flow(a, NAME, folder, tpl, publish=False)
        body = g.call_trigger(wid, tpl[0]["id"], False)
        t = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=body)
        a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={**body, "id": t["id"]})
        time.sleep(2)
        g.publish(a, wid, NAME, folder)
        trs = [x for x in a.triggers(LOC, wid) if not x.get("deleted")]
        print(f"   ✓ {NAME} {wid} {a.workflow(LOC, wid).get('status')} · gatilhos "
              f"{[(x.get('type'), x.get('active'), x.get('conditions')) for x in trs]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
