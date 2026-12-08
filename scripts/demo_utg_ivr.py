#!/usr/bin/env python3
"""TEMPORARY prospect demo (Unified Technologies Group, Toronto; Pedro 8/12): a basic IVR on an idle number.

No new sub-account (creating one notifies the team) and no number purchase: a NEW workflow in the agency's own
"Pool Profits" sub-account, tied only to the idle toll-free "Pool's number 481" (+1 888-979-4769, no forwarding, no
IVR before). Nothing else in that account changes. Menu: 1 support / 2 new clients / 3 accounting, each says
"Connecting you to …" and rings Pedro's cell for 20 s; not answered → voicemail. No key → menu repeats once
(gather loop 2) → voicemail. No tags (the account has tag-triggered automations).

    python3 scripts/demo_utg_ivr.py plan
    python3 scripts/demo_utg_ivr.py apply      # create + publish + trigger on the 888 number
    python3 scripts/demo_utg_ivr.py cleanup    # delete trigger + workflow (+ test contacts listed by the caller)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import uuid

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency  # noqa: E402
from pp_ivr import IS_OPS, NEST, link  # noqa: E402

LOC = "wohRifObKPEykgu17LJu"  # Pool Profits (agency's own)
NUMBER = "+18889794769"
NAME = "ZZ DEMO - UTG IVR (temporary)"
RING = {"country": "BR", "phone": "+5537998339401", "displayValue": "+55 37 99833-9401", "isValid": True}
GREETING = ("Thank you for calling Unified Technologies Group. For support, press 1. For new clients, press 2. "
            "For accounting, press 3.")
VOICEMAIL = "Please leave a message after the tone and we will call you back."
OPTIONS = [("1", "1 - Support", "Connecting you to support."),
           ("2", "2 - New clients", "Connecting you to our new client team."),
           ("3", "3 - Accounting", "Connecting you to accounting."),
           (None, "No input", None)]
BDIR = ROOT / "backup" / "pool-profits"


def nid() -> str:
    return str(uuid.uuid4())


def say(text: str) -> dict:
    return {"id": nid(), "name": text[:40], "type": "ivr_say",
            "attributes": {"widgetType": "say", "language": "en-US", "voice": "woman", "message": text, "loop": 1,
                           "type": "ivr_say"}}


def voicemail(index: int) -> dict:
    return {"id": nid(), "name": "Record voicemail", "type": "ivr_collect_voicemail", "stepIndex": index,
            "attributes": {"sayPlayAttributes": {"loop": 1, "widgetType": "say", "message": VOICEMAIL,
                                                 "type": "ivr_say", "language": "en-US", "voice": "woman"},
                           "isSayPlayOn": True, "timeout": 5, "finishOnKey": "", "maxLength": 300,
                           "playBeep": True, "type": "ivr_collect_voicemail"}}


def build() -> list[dict]:
    gather = nid()
    transitions = [{"id": nid(), "name": name, "condition": digit or "None",
                    "conditionType": "user-defined" if digit else "default",
                    "isPrimaryBranch": False, "description": "", "attributes": {}} for digit, name, _ in OPTIONS]
    steps = [{"id": gather, "order": 0, "name": "Main menu", "type": "ivr_gather", "cat": "multi-path",
              "stepIndex": 1, "next": [t["id"] for t in transitions],
              "attributes": {"loop": 2, "timeout": 5, "numDigits": 1, "enableFinishOnKey": False,
                             "widgetType": "say", "convertToMultipath": True, "name": "Main menu",
                             "type": "ivr_gather", "language": "en-US", "voice": "woman",
                             "message": GREETING, "cat": "multi-path", "transitions": transitions}}]
    index = 2
    for t, (digit, name, intro) in zip(transitions, OPTIONS):
        trans = {"id": t["id"], "name": name, "type": "transition", "cat": "transition", "attributes": {},
                 "order": 1, "parent": gather, "parentKey": gather}
        if not digit:  # no key after the repeat → voicemail
            branch = link(t["id"], [voicemail(index)])
            index += 1
            trans["next"] = branch[0]["id"]
            steps += [trans, *branch]
            continue
        connect_index, vm_index = index, index + 1
        index += 2
        cond, yes, no = nid(), nid(), nid()
        branch = [say(intro),
                  {"id": nid(), "name": "Ring Pedro", "type": "ivr_connect_call", "stepIndex": connect_index,
                   "attributes": {"timeout": 20, "timeLimit": 3600, "userId": "", "users": [],
                                  "detectVoicemail": False, "isSayPlayOn": False, "record": "record-from-answer",
                                  "customNumbers": [RING],
                                  "sayPlayAttributes": {"loop": 1, "widgetType": "say",
                                                        "message": "This is an automated call from workflows",
                                                        "language": "en-US", "voice": "woman", "type": "ivr_say"}}},
                  {"id": cond, "name": "Answered?", "type": "if_else", "cat": "conditions", "comments": [],
                   "nodeType": "condition-node", "next": [yes, no],
                   "attributes": {"currentRecipeType": "CUSTOM", "operator": "and", "if": True,
                                  "conditionName": "Condition", "version": 2, "noneBranchName": "Answered",
                                  "branches": [{"id": yes, "name": "Not answered", "operator": "and",
                                                "showErrors": False,
                                                "branchNameError": "Branch name cannot be empty!",
                                                "segments": [{"__segmentId": nid(), "operator": "and",
                                                              "conditions": [{
                                                                  "conditionType": "ivr_connect_call",
                                                                  "conditionSubType": f"{connect_index}.dialCallStatus",
                                                                  "conditionOperator": "!=",
                                                                  "conditionValue": "completed",
                                                                  "__conditionId": nid(), "ifElseNodeId": "",
                                                                  "__customFieldType__": "standard",
                                                                  "isWait": False, "nestedDropdownTypes": NEST,
                                                                  "allowIsOperatorTypes": IS_OPS}]}]}]}}]
        trans["next"] = branch[0]["id"]
        steps += [trans, *link(t["id"], branch)]
        for bid, bname, kind, sib in ((yes, "Not answered", "branch-yes", no), (no, "Answered", "branch-no", yes)):
            steps.append({"id": bid, "order": len(branch), "name": bname, "type": "if_else", "parent": cond,
                          "parentKey": cond, "cat": "conditions", "sibling": [sib], "comments": [], "nodeType": kind,
                          "attributes": {"if": False, "conditionName": "Condition", "operator": "and",
                                         "branches": []} if kind == "branch-yes" else {"else": True}})
        vm = link(yes, [voicemail(vm_index)])
        next(s for s in steps if s["id"] == yes)["next"] = vm[0]["id"]
        steps += vm
    return steps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["plan", "apply", "cleanup"])
    args = ap.parse_args()
    a = Agency()
    if a.location(LOC)["name"] != "Pool Profits":
        sys.exit("wrong sub-account")
    nums = a.call("GET", SERVICES, f"/phone-system/numbers/location/{LOC}")["numbers"]
    line = next(n for n in nums if n["phoneNumber"] == NUMBER)
    existing = next((w for w in a.workflows(LOC) if w["name"] == NAME), None)
    print(f"   {NUMBER} ({line.get('friendlyName')}): inbound {line.get('inboundCallService')}, "
          f"forward {line.get('forwardingNumber') or '-'}; demo workflow: {existing and existing['id']}")
    if args.mode == "plan":
        for s in build():
            print(f"   [{s['type']}] {s['name']}")
        return 0
    BDIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    if args.mode == "cleanup":
        if existing:
            (BDIR / f"demo-utg-workflow-{existing['id']}-{stamp}.json").write_text(json.dumps(a.workflow(LOC, existing["id"])))
            for t in a.triggers(LOC, existing["id"]):
                a.call("DELETE", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}")
            a.call("DELETE", BACKEND, f"/workflow/{LOC}/{existing['id']}")
            print(f"   deleted workflow {existing['id']}")
        return 0
    if line.get("inboundCallService") and not existing:
        sys.exit("number already has an inbound service, stopping")
    (BDIR / f"phone-numbers-{stamp}.json").write_text(json.dumps(nums))
    if existing:
        wid, version = existing["id"], a.workflow(LOC, existing["id"]).get("version", 1)
    else:
        res = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": NAME, "status": "draft"})
        wid, version = res.get("id") or res.get("_id"), 1
    steps = build()
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={
        "name": NAME, "version": version, "status": "published", "allowMultiple": True,
        "workflowData": {"templates": steps}})
    trig = {"type": "ivr_incoming_call", "name": "Start IVR Trigger", "masterType": "highlevel", "schedule_config": {},
            "conditions": [{"operator": "contains-any", "field": "inbound_number", "value": [NUMBER],
                            "title": "In phone number", "type": "multiselect", "id": "inbound-twilio-number"}],
            "actions": [{"workflow_id": wid, "type": "add_to_workflow"}], "workflowId": wid, "workflow_id": wid,
            "location_id": LOC, "targetActionId": steps[0]["id"]}
    cur = [t for t in a.triggers(LOC, wid) if not t.get("deleted")]
    if cur:
        a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{cur[0]['id']}", body={**trig, "id": cur[0]["id"]})
    else:
        res = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=trig)
        if res.get("id"):
            a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{res['id']}", body={**trig, "id": res["id"]})
    time.sleep(5)
    got = a.workflow(LOC, wid)
    trs = a.triggers(LOC, wid)
    line = next(n for n in a.call("GET", SERVICES, f"/phone-system/numbers/location/{LOC}")["numbers"]
                if n["phoneNumber"] == NUMBER)
    print(f"   workflow {wid}: {got['status']}, {len(got['workflowData']['templates'])} steps; "
          f"triggers {[(t['id'], t.get('active')) for t in trs]}; number inbound now {line.get('inboundCallService')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
