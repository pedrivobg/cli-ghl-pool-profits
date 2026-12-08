#!/usr/bin/env python3
"""Add "not answered → text + e-mail alert → voicemail" after the Connect call of an IVR whose call just ends
(Frank 8/12: Sparkling + Reign; Bob's alert also by e-mail to pierce.benefits@gmail.com). Shape copied from
Bahama Blue's live IVR (if/else on "<stepIndex>.dialCallStatus" != completed). Also sets the ring time.
GET + backup, re-read and check. The answered path and the gather are untouched.

    python3 scripts/pp_ivr_voicemail.py sparkling|reign [--apply]
"""
from __future__ import annotations

import argparse, json, time, uuid

from _common import ROOT, load_dotenv
from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

ACC = {
    "sparkling": {"loc": "G9jACRTK8rh04j29ZTQf", "wf": "e3e9ed5f-06aa-4ebd-8aff-02402beeab01", "slug": "sparkling-clear",
                  "user": "jNSBqifkH0ga5nr1NlRr", "emails": ["pierce.benefits@gmail.com"]},
    "reign": {"loc": "jvu0xE8rfMFiT00he8m7", "wf": "96950f43-37de-4ab6-889d-87cabc895f51", "slug": "reign-pool-services",
              "user": "tEQPd01D65nOVEPPiMH0", "emails": ["reignpoolservices@gmail.com"]},
}
RING = 25
VM = ("We're sorry we missed your call. Please leave a message with your name and the service you're calling about "
      "after the beep. Thank you.")
SMS = ("Missed call from {{contact.name}} {{contact.phone}} on your business line. They were sent to voicemail: "
       "listen in the Pool Profits app (Conversations) and call them back.")
NEST = ["inboundWebhookRequest", "sheet", "datetime_formatter", "custom_webhook", "array_functions", "ivr_gather",
        "ivr_connect_call", "custom_code", "ai_agent", "task-notification", "event"]
IS_OPS = ["contact_reply", "inboundWebhookRequest", "custom_webhook", "custom_code", "ai_agent", "contact_detail",
          "array_functions", "appointment", "service_booking", "rental_booking"]


def nid() -> str:
    return str(uuid.uuid4())


def build(tpl: list[dict], cfg: dict) -> list[dict]:
    conn = [s for s in tpl if s.get("type") == "ivr_connect_call"]
    assert len(conn) == 1 and not conn[0].get("next"), "esperava 1 Connect call sem passo depois"
    c = conn[0]
    c["attributes"]["timeout"] = RING
    idx = max(int(s.get("stepIndex") or 0) for s in tpl) + 1  # unique (Sparkling/Reign: gather and connect were both 1)
    c["stepIndex"] = idx
    vm_idx = idx + 1
    parent = c.get("parent")
    cond, yes, no, sms, mail, vm = nid(), nid(), nid(), nid(), nid(), nid()
    c["next"] = cond
    new = [
        {"id": cond, "parent": parent, "order": (c.get("order") or 0) + 1, "name": "Answered?", "type": "if_else",
         "cat": "conditions", "next": [yes, no], "comments": [], "nodeType": "condition-node", "parentKey": c["id"],
         "attributes": {"currentRecipeType": "CUSTOM", "operator": "and", "if": True, "conditionName": "Condition",
                        "version": 2, "noneBranchName": "Answered",
                        "branches": [{"id": yes, "name": "Not answered", "operator": "and", "showErrors": False,
                                      "branchNameError": "Branch name cannot be empty!",
                                      "segments": [{"__segmentId": nid(), "operator": "and", "conditions": [{
                                          "conditionType": "ivr_connect_call", "conditionSubType": f"{idx}.dialCallStatus",
                                          "conditionOperator": "!=", "conditionValue": "completed", "__conditionId": nid(),
                                          "ifElseNodeId": "", "__customFieldType__": "standard", "isWait": False,
                                          "nestedDropdownTypes": NEST, "allowIsOperatorTypes": IS_OPS}]}]}]}},
        {"id": yes, "parent": cond, "order": 0, "name": "Not answered", "type": "if_else", "cat": "conditions",
         "next": sms, "sibling": [no], "comments": [], "nodeType": "branch-yes", "parentKey": cond,
         "attributes": {"if": False, "conditionName": "Condition", "operator": "and", "branches": []}},
        {"id": no, "parent": cond, "order": 0, "name": "Answered", "type": "if_else", "cat": "conditions",
         "sibling": [yes], "comments": [], "nodeType": "branch-no", "parentKey": cond, "attributes": {"else": True}},
        {"id": sms, "parent": yes, "order": 0, "parentKey": yes, "next": mail, "name": "Text owner - missed call",
         "type": "internal_notification", "attributes": {"type": "sms", "sms": {
             "body": SMS, "userType": "user", "selectedUser": [cfg["user"]], "attachments": []}}},
    ]
    prev = sms
    for i, to in enumerate(cfg["emails"]):
        sid = mail if i == 0 else nid()
        if i:
            next(s for s in new if s["id"] == prev)["next"] = sid
        new.append({"id": sid, "parent": yes, "order": 1 + i, "parentKey": prev, "name": f"Email {to} - missed call",
                    "type": "internal_notification", "attributes": {"type": "email", "email": {
                        "userType": "custom_email", "to": to, "subject": "Missed call from {{contact.name}}",
                        "html": "<p>Missed call from <b>{{contact.name}}</b> {{contact.phone}} on your business line.</p>"
                                "<p>They were sent to voicemail. Listen in the Pool Profits app (Conversations) "
                                "and call them back.</p>"}}})
        prev = sid
    next(s for s in new if s["id"] == prev)["next"] = vm
    new.append({"id": vm, "stepIndex": vm_idx, "parent": yes, "order": 1 + len(cfg["emails"]), "parentKey": prev,
                "name": "Record voicemail", "type": "ivr_collect_voicemail",
                "attributes": {"sayPlayAttributes": {"loop": 1, "widgetType": "say", "message": VM, "type": "ivr_say",
                                                     "language": "en-US", "voice": "woman"},
                               "isSayPlayOn": True, "timeout": 5, "finishOnKey": "", "maxLength": 3600,
                               "playBeep": True, "type": "ivr_collect_voicemail"}})
    return tpl + new


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("acc", choices=ACC); ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(); load_dotenv(); a = Agency(); cfg = ACC[args.acc]
    LOC, WF = cfg["loc"], cfg["wf"]
    live = a.workflow(LOC, WF)
    if any(s.get("type") == "ivr_collect_voicemail" for s in live["workflowData"]["templates"]):
        print("já tem voicemail"); return 0
    tpl = build(json.loads(json.dumps(live["workflowData"]["templates"])), cfg)
    for s in tpl:
        print(f"  {s['type']:24} {s.get('name')} -> {s.get('next')}")
    if not args.apply:
        return 0
    bdir = ROOT / "backup" / cfg["slug"]; bdir.mkdir(parents=True, exist_ok=True)
    trs = [t for t in a.triggers(LOC, WF) if not t.get("deleted")]
    (bdir / f"workflow-{WF}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps({"workflow": live, "triggers": trs}))
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{WF}", body={
        "name": live["name"], "version": live.get("version", 1), "status": live["status"],
        "parentId": live.get("parentId"), "allowMultiple": live.get("allowMultiple", True),
        "workflowData": {"templates": tpl}})
    time.sleep(5)
    got = a.workflow(LOC, WF)
    g = got["workflowData"]["templates"]
    conn = next(s for s in g if s["type"] == "ivr_connect_call")
    t2 = [t for t in a.triggers(LOC, WF) if not t.get("deleted")]
    ok = (got["status"] == live["status"] and len(g) == len(tpl) and conn["attributes"]["timeout"] == RING
          and conn["attributes"].get("users") == next(s for s in live["workflowData"]["templates"]
                                                      if s["type"] == "ivr_connect_call")["attributes"].get("users")
          and any(s["type"] == "ivr_collect_voicemail" for s in g) and len(t2) == len(trs) and all(t.get("active") for t in t2))
    print(("✓" if ok else "✗ VERIFICAR"), got["status"], "v", got.get("version"), "passos", len(g), "ring", conn["attributes"]["timeout"],
          "gatilhos ativos", [t.get("active") for t in t2])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
