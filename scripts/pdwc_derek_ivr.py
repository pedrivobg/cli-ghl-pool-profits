#!/usr/bin/env python3
"""Pool Duck Wesley Chapel: Derek Vinci as backup on every inbound call, on his computer only (Ed 18/12, e-mail
1a28a60fdb0a5c12: "the line could ring to Debbie and his computer simultaneously ... do not ring his phone").

Today the 4 lines (main 606-0773, AdWords 815-7946, LSA 934-7946, Facebook 670-3825) only forward to Debbie's cell
(+1 352-806-9600). A plain forward can't ring a user too, so this builds a small IVR "Ring Debbie + Derek":
one Connect Call that rings, at the same time, Debbie's cell (custom number, as today) and Derek's USER
(x8hrZcUKMPvjfaAe10yo: rings his Pool Profits web app / app, NOT his cell +1 813-404-1188, which is not in the step).
30 s, so Debbie's cell voicemail still picks up first like today; if nothing answers → tag "missed call" (with an IVR
every call is "completed", so the call_status "missed" trigger stops; "Answered Incoming Call To Pipeline" already
creates the card for every call, the tag keeps the missed-call mark) → voicemail.

    GHL_AGENCY=poolduck python3 scripts/pdwc_derek_ivr.py plan
    GHL_AGENCY=poolduck python3 scripts/pdwc_derek_ivr.py apply       # DRAFT, no trigger: nothing changes on the lines
    GHL_AGENCY=poolduck python3 scripts/pdwc_derek_ivr.py go-live     # trigger on the 4 lines + publish (test call right after)
    GHL_AGENCY=poolduck python3 scripts/pdwc_derek_ivr.py rollback    # delete trigger + back to draft (lines forward to Debbie again)

GET + backup before writes (backup/pool-duck-wesley-chapel/). Run pp_call_check after go-live/rollback.
"""
from __future__ import annotations

import json
import sys
import time

from _common import ROOT, load_dotenv
from pp_ivr import IS_OPS, NEST, link, nid

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC, NAME = "uJr8H2qaQM5ffZxeYFqn", "Ring Debbie + Derek (desktop)"
DEREK = "x8hrZcUKMPvjfaAe10yo"
DEBBIE_CELL, DEBBIE_DISPLAY = "+13528069600", "(352) 806-9600"
LINES = ["+18136060773", "+18138157946", "+18139347946", "+18136703825"]
BDIR = ROOT / "backup" / "pool-duck-wesley-chapel"
VM_TEXT = ("Thank you for calling Pool Duck. Sorry we missed your call. Please leave your name, number and a short "
           "message and we'll call you back as soon as possible.")


def say(text: str) -> dict:
    return {"loop": 1, "widgetType": "say", "message": text, "type": "ivr_say", "language": "en-US", "voice": "woman"}


def steps() -> list[dict]:
    ring = {"id": nid(), "order": 0, "name": "Ring Debbie (cell) + Derek (computer)", "type": "ivr_connect_call",
            "stepIndex": 1, "attributes": {
                "timeout": 30, "timeLimit": 3600, "userId": "", "users": [DEREK], "detectVoicemail": False,
                "isSayPlayOn": False, "record": "record-from-answer", "sayPlayAttributes": say(""),
                "customNumbers": [{"country": "US", "phone": DEBBIE_CELL, "displayValue": DEBBIE_DISPLAY,
                                   "isValid": True}]}}
    check, not_answered, answered = nid(), nid(), nid()
    q = {"id": check, "order": 1, "parent": ring["id"], "parentKey": ring["id"], "name": "Answered?", "type": "if_else",
         "cat": "conditions", "comments": [], "nodeType": "condition-node", "next": [not_answered, answered],
         "attributes": {"currentRecipeType": "CUSTOM", "operator": "and", "if": True, "conditionName": "Condition",
                        "version": 2, "noneBranchName": "Answered",
                        "branches": [{"id": not_answered, "name": "Not answered", "operator": "and",
                                      "showErrors": False, "branchNameError": "Branch name cannot be empty!",
                                      "segments": [{"__segmentId": nid(), "operator": "and", "conditions": [{
                                          "conditionType": "ivr_connect_call", "conditionSubType": "1.dialCallStatus",
                                          "conditionOperator": "!=", "conditionValue": "completed",
                                          "__conditionId": nid(), "ifElseNodeId": "",
                                          "__customFieldType__": "standard", "isWait": False,
                                          "nestedDropdownTypes": NEST, "allowIsOperatorTypes": IS_OPS}]}]}]}}
    ring["next"] = check
    branches = [{"id": not_answered, "name": "Not answered", "type": "if_else", "parent": check, "parentKey": check,
                 "cat": "conditions", "sibling": [answered], "comments": [], "nodeType": "branch-yes", "order": 2,
                 "attributes": {"if": False, "conditionName": "Condition", "operator": "and", "branches": []}},
                {"id": answered, "name": "Answered", "type": "if_else", "parent": check, "parentKey": check,
                 "cat": "conditions", "sibling": [not_answered], "comments": [], "nodeType": "branch-no", "order": 2,
                 "attributes": {"else": True}}]
    tag = {"id": nid(), "name": "Tag missed call", "type": "add_contact_tag",
           "attributes": {"tags": ["missed call"], "type": "add_contact_tag"}}
    vm = {"id": nid(), "name": "Record voicemail", "type": "ivr_collect_voicemail", "stepIndex": 2,
          "attributes": {"sayPlayAttributes": say(VM_TEXT), "isSayPlayOn": True, "timeout": 5, "finishOnKey": "",
                         "maxLength": 360, "playBeep": True, "type": "ivr_collect_voicemail"}}
    missed = link(not_answered, [tag, vm])
    branches[0]["next"] = missed[0]["id"]
    return [ring, q, *branches, *missed]


def backup(a: Agency, wid: str, tag: str) -> dict:
    live = a.workflow(LOC, wid)
    BDIR.mkdir(parents=True, exist_ok=True)
    (BDIR / f"{tag}-{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(
        json.dumps({"workflow": live, "triggers": a.triggers(LOC, wid)}))
    return live


def lines(a: Agency) -> None:
    for n in a.call("GET", SERVICES, f"/phone-system/numbers/location/{LOC}").get("numbers", []):
        print(f"   {n['phoneNumber']} fwd={n.get('forwardingNumber')} inbound={n.get('inboundCallService')}")


def main() -> int:
    mode = (sys.argv[1:2] or ["plan"])[0]
    load_dotenv()
    a = Agency()
    if a.location(LOC)["name"] != "Pool Duck Wesley Chapel":
        sys.exit("sub-conta errada")
    if DEREK not in {u["id"] for u in a.users(LOC)}:
        sys.exit("Derek não é usuário da conta")
    existing = next((w for w in a.workflows(LOC) if w["name"] == NAME), None)
    if mode == "plan":
        print(" · ".join(f"[{s['type']}] {s['name']}" for s in steps()), "| existe:", bool(existing))
        lines(a)
        return 0
    if mode == "apply":
        if existing:
            live = backup(a, existing["id"], "workflow")
            if live["status"] == "published":
                sys.exit("já publicado: não reconstruir por cima")
            wid, version = existing["id"], live.get("version", 1)
        else:
            res = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": NAME, "parentId": None, "status": "draft"})
            wid, version = res.get("id") or res.get("_id"), 1
        a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={
            "name": NAME, "version": version, "status": "draft", "parentId": None, "allowMultiple": True,
            "workflowData": {"templates": steps()}})
        time.sleep(3)
        got = a.workflow(LOC, wid)
        ring = got["workflowData"]["templates"][0]["attributes"]
        print(f"   ✓ {NAME}: {got['status']} · {len(got['workflowData']['templates'])} passos · users={ring.get('users')}"
              f" numbers={[c['phone'] for c in ring.get('customNumbers', [])]} · {wid}")
        lines(a)
        return 0
    if not existing:
        sys.exit("rodar apply antes")
    wid = existing["id"]
    live = backup(a, wid, "pre-" + mode)
    if mode == "go-live":
        owned = {n["phoneNumber"] for n in a.call("GET", SERVICES, f"/phone-system/numbers/location/{LOC}")["numbers"]}
        if not set(LINES) <= owned:
            sys.exit(f"linhas faltando: {set(LINES) - owned}")
        first = live["workflowData"]["templates"][0]["id"]
        body = {"type": "ivr_incoming_call", "name": "Start IVR Trigger", "masterType": "highlevel",
                "schedule_config": {}, "workflowId": wid, "workflow_id": wid, "location_id": LOC,
                "actions": [{"workflow_id": wid, "type": "add_to_workflow"}], "targetActionId": first,
                "conditions": [{"operator": "contains-any", "field": "inbound_number", "value": LINES,
                                "title": "In phone number", "type": "multiselect", "id": "inbound-twilio-number"}]}
        current = [t for t in a.triggers(LOC, wid) if not t.get("deleted")]
        if current:
            a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{current[0]['id']}", body={**body, "id": current[0]["id"]})
        else:
            t = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=body)
            a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={**body, "id": t["id"]})
        status = "published"
    elif mode == "rollback":
        for t in a.triggers(LOC, wid):
            if not t.get("deleted"):
                a.call("DELETE", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}")
        status = "draft"
    else:
        sys.exit(__doc__)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={
        "name": NAME, "version": live.get("version", 1), "status": status, "parentId": live.get("parentId"),
        "workflowData": {"templates": live["workflowData"]["templates"]}})
    time.sleep(5)
    print(f"   {NAME}: {a.workflow(LOC, wid)['status']} · "
          f"{[(t['type'], t.get('active')) for t in a.triggers(LOC, wid) if not t.get('deleted')]}")
    lines(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
