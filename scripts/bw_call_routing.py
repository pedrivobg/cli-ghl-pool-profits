#!/usr/bin/env python3
"""Blissful Waters: their line rings Jason first for 20 s, then their eVoice main line (the number it forwarded to)
(Frank 31/12, e-mail "Blissful Waters Pool Care – Call Routing, Voicemail & Missed Call Text-Back").

Uses the account's own "Sequential Call Routing" (snapshot draft, BluVantage shape): Ring Jason (cell, 20 s) →
not completed → Ring main line (eVoice, 30 s; their IVR + voicemail-to-text keep working there) → not completed →
tag "missed call" (missed-call text-back) + GHL voicemail. Before: the number forwarded straight to the main line.
detectVoicemail off on both (AMD flags people as machine; the eVoice IVR would be skipped).
Also the missed-call text (template "New Lead - SMS 1 - Initial Outreach") says Jason instead of the owner custom
value (Brian); the custom value stays (emails use it).

GET + backup first; re-reads workflow, trigger, line. `pp_call_check.py --quiet` after.

    python3 scripts/bw_call_routing.py            # plan
    python3 scripts/bw_call_routing.py --apply    # publish
"""
from __future__ import annotations

import argparse
import copy
import json
import time
import uuid

from _common import ROOT, load_dotenv

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC = "KEJlwJ9kRS8u9QM5kv1X"
WF = "23e0eb3d-b3e3-4c1f-bca8-69fd2e8b0995"
# numbers are read live (no client contact data in the repo): the account's only line, the number it forwarded to
# (= their eVoice main line) and the phone of the user named Jason.


def num(e164: str) -> dict:
    d = e164[-10:]
    return {"country": "US", "phone": e164, "displayValue": f"({d[:3]}) {d[3:6]}-{d[6:]}", "isValid": True}


LINE = JASON = MAIN = None
SNIP = "XdrOYQrPLHyyzuTrCXcS"
VM = ("Thank you for calling Blissful Waters Pool Care. Sorry we missed you. Please leave your name, number and what "
      "you need after the beep, and we'll call you back as soon as we can.")
DROP = {"_id", "createdAt", "updatedAt", "deleted", "__v", "active", "date_added", "date_updated"}


def build(tpl: list[dict]) -> list[dict]:
    t = {s["id"]: copy.deepcopy(s) for s in tpl}
    by_name = lambda n: next(s for s in t.values() if s["name"] == n)  # noqa: E731
    r1, r2 = by_name("Ring Fred"), by_name("Ring Paul")
    for r, name, num, secs in ((r1, "Ring Jason (cell)", JASON, 20), (r2, "Ring Main Line (eVoice)", MAIN, 30)):
        r["name"] = name
        r["attributes"].update({"timeout": secs, "users": [], "userId": "", "customNumbers": [num],
                                "detectVoicemail": False, "isSayPlayOn": False})
    q1, q2 = t[r1["next"]], t[r2["next"]]
    q1["attributes"]["conditionName"] = "Did Jason Answer?"
    q2["attributes"]["conditionName"] = "Did the main line answer?"
    q2["attributes"]["branches"][0]["segments"][0]["conditions"][0]["conditionSubType"] = "2.dialCallStatus"
    no2 = t[q2["next"][0]]
    vm = t[no2["next"]]
    vm["attributes"]["sayPlayAttributes"] = {"loop": 1, "widgetType": "say", "message": VM, "type": "ivr_say",
                                            "language": "en-US", "voice": "woman"}
    tag = {"id": str(uuid.uuid4()), "order": 0, "parent": no2["id"], "parentKey": no2["id"], "name": "Add Tag missed call",
           "type": "add_contact_tag", "attributes": {"tags": ["missed call"]}, "next": vm["id"]}
    no2["next"] = tag["id"]
    vm["parentKey"] = tag["id"]
    vm["order"] = 1
    out = []
    for s in tpl:
        out.append(t[s["id"]])
        if s["id"] == no2["id"]:
            out.append(tag)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    assert a.location(LOC)["name"] == "Blissful Waters Pool Care"
    live = a.workflow(LOC, WF)
    trigs = [x for x in a.triggers(LOC, WF) if not x.get("deleted")]
    nums = a.call("GET", SERVICES, f"/phone-system/numbers/location/{LOC}").get("numbers", [])
    snip = next(s for s in a.snippets(LOC) if s["_id"] == SNIP)
    tpl = live["workflowData"]["templates"]
    global LINE, JASON, MAIN
    LINE = nums[0]["phoneNumber"]
    JASON = num(next(u["phone"] for u in a.users(LOC) if (u.get("firstName") or "").lower() == "jason"))
    MAIN = num(nums[0].get("forwardingNumber") or "")
    if any(s["name"] == "Ring Jason (cell)" for s in tpl):
        print("ja aplicado")
    else:
        tpl = build(tpl)
    for s in tpl:
        at = s.get("attributes", {})
        print(f"  [{s['type']}] {s['name']} {[c['phone'] for c in at.get('customNumbers', [])]} {at.get('timeout', '')}")
    body_txt = snip["template"]["body"].replace("{{custom_values.owner_first_name}}", "Jason")
    print("  SMS 1:", body_txt)
    if not args.apply:
        return 0
    bdir = ROOT / "backup" / "blissful-waters-pool-care"
    bdir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    (bdir / f"workflow-{WF}-{stamp}.json").write_text(json.dumps(live))
    (bdir / f"triggers-{WF}-{stamp}.json").write_text(json.dumps(trigs))
    (bdir / f"phone-numbers-{stamp}.json").write_text(json.dumps(nums))
    (bdir / f"snippet-{SNIP}-{stamp}.json").write_text(json.dumps(snip))
    for tr in trigs:
        cond = next(c for c in tr["conditions"] if c.get("field") == "inbound_number")
        cond["value"] = [LINE]
        body = {k: v for k, v in tr.items() if k not in DROP}
        body.update({"workflowId": WF, "workflow_id": WF, "location_id": LOC, "targetActionId": tpl[0]["id"]})
        a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{tr['id']}", body=body)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{WF}", body={
        "name": live["name"], "version": live.get("version", 1), "status": "published",
        "parentId": live.get("parentId"), "allowMultiple": True, "workflowData": {"templates": tpl}})
    if snip["template"]["body"] != body_txt:
        tp = dict(snip["template"]); tp["body"] = body_txt
        a.call("PUT", BACKEND, f"/snippets/{LOC}/{SNIP}", body={"name": snip["name"], "type": snip["type"], "template": tp})
    time.sleep(15)
    after = a.workflow(LOC, WF)
    print("reread:", after.get("status"), len(after["workflowData"]["templates"]), "passos")
    for tr in a.triggers(LOC, WF):
        print("  trigger", tr["type"], tr.get("active"), [c.get("value") for c in tr["conditions"]])
    for n in a.call("GET", SERVICES, f"/phone-system/numbers/location/{LOC}").get("numbers", []):
        print("  line", n["phoneNumber"], "fwd", n.get("forwardingNumber"), "svc", n.get("inboundCallService"))
    for _ in range(6):
        time.sleep(10)
        s2 = next(s for s in a.snippets(LOC) if s["_id"] == SNIP)
        if s2["template"]["body"] == body_txt:
            print("  SMS 1 ok")
            break
    else:
        print("  SMS 1 ainda antigo (leitura atrasada?)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
