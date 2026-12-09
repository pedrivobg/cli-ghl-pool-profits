#!/usr/bin/env python3
"""TEMPORARY marketing demo for the prospect UTG (Pedro 9/12), in the agency's own "Pool Profits" sub-account.

Everything is new and named "ZZ DEMO - UTG …"; workflows stay DRAFT (never published, so their triggers are inactive
and nothing is sent). Form, custom field and pipelines were made inline (ids in backup/pool-profits/demo-utg-made.json).

    python3 scripts/demo_utg_mkt.py flows      # create/refresh the two draft workflows
    python3 scripts/demo_utg_mkt.py cleanup    # delete everything listed in demo-utg-made.json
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
from pp_ivr import IS_OPS, NEST  # noqa: E402

LOC = "wohRifObKPEykgu17LJu"
MADE = ROOT / "backup" / "pool-profits" / "demo-utg-made.json"
TAG = "zz-demo-utg"
NOTIFY_TO = "pedro@poolprofits.com"
WELCOME, NURTURE = "ZZ DEMO - UTG Welcome flow", "ZZ DEMO - UTG Back to nurture"


def nid() -> str:
    return str(uuid.uuid4())


def p(text: str) -> str:
    return f'<p style="margin:0px;font-family:arial,helvetica,sans-serif;font-size:15px;">{text}</p>'


def email(name: str, subject: str, paras: list[str]) -> dict:
    return {"id": nid(), "name": name, "type": "email",
            "attributes": {"fieldDefaults": {}, "conditions": [], "attachments": [],
                           "trackingOptions": {"hasTrackingLinks": False, "hasUtmTracking": False, "hasTags": False},
                           "from_name": "Unified Technologies Group", "from_email": "", "subject": subject,
                           "html": "<br>".join(p(x) for x in paras)}}


def chain(parent: str, nodes: list[dict]) -> list[dict]:
    for i, n in enumerate(nodes):
        n["order"] = i
        n["parent"] = parent if parent else None
        n["parentKey"] = nodes[i - 1]["id"] if i else (parent or None)
        if i + 1 < len(nodes):
            n["next"] = nodes[i + 1]["id"]
    return nodes


def welcome_steps(m: dict, t_reply: str, t_booked: str) -> list[dict]:
    mk, sl = m["pipeline:ZZ DEMO - UTG Marketing"], m["pipeline:ZZ DEMO - UTG Sales"]
    cond, yes, no = nid(), nid(), nid()

    def is_trigger(tid: str) -> dict:
        return {"conditionType": "trigger", "conditionSubType": "trigger", "conditionOperator": "==",
                "conditionValue": tid, "__conditionId": nid(), "ifElseNodeId": "", "isWait": False,
                "nestedDropdownTypes": NEST, "allowIsOperatorTypes": IS_OPS}
    top = {"id": cond, "order": 0, "name": "Replied or booked?", "type": "if_else", "cat": "conditions",
           "nodeType": "condition-node", "comments": [], "next": [yes, no], "parent": None, "parentKey": None,
           "attributes": {"currentRecipeType": "CUSTOM", "operator": "and", "if": True, "conditionName": "Condition",
                          "version": 2, "noneBranchName": "New form lead",
                          "branches": [{"id": yes, "name": "Replied or booked (goal)", "operator": "or",
                                        "showErrors": False, "branchNameError": "Branch name cannot be empty!",
                                        "segments": [{"__segmentId": nid(), "operator": "or",
                                                      "conditions": [is_trigger(t_reply), is_trigger(t_booked)]}]}]}}
    goal = chain(yes, [
        {"id": nid(), "name": "Move to Sales > Discovery", "type": "internal_update_opportunity",
         "workflowsActionType": "INTERNAL",
         "attributes": {"allowBackward": True, "type": "internal_update_opportunity", "__customInputs__": {},
                        "__customInputFields__": [
                            {"__customInputs__": {}, "dataType": "SINGLE_OPTIONS", "filterField": "pipelineId",
                             "value": sl["id"], "valueFieldType": "select"},
                            {"__customInputs__": {}, "dataType": "SINGLE_OPTIONS", "filterField": "pipelineStageId",
                             "value": sl["stages"]["Discovery"], "valueFieldType": "select"}]}},
        {"id": nid(), "name": "Notify Pedro", "type": "internal_notification",
         "attributes": {"type": "email", "email": {
             "userType": "custom_email", "to": NOTIFY_TO, "from_name": "UTG Demo", "from_email": "",
             "subject": "New lead engaged: {{contact.name}}",
             "html": p("{{contact.name}} ({{contact.email}}) replied or booked a meeting. "
                       "The opportunity moved to Sales &gt; Discovery.")}}},
        {"id": nid(), "name": "Task: Call new lead", "type": "task-notification",
         "attributes": {"type": "task_notification", "title": "Call new lead",
                        "body": p("Call {{contact.name}} ({{contact.company_name}}). They replied or booked."),
                        "assignedTo": "contact.assigned_user",
                        "dueDate": {"duration": 1, "unit": "days", "skipWeekends": False}, "__customInputs__": {}}},
    ])
    main = chain(no, [
        {"id": nid(), "name": f"Add tag {TAG}", "type": "add_contact_tag", "attributes": {"tags": [TAG]}},
        {"id": nid(), "name": "Create Opportunity: Marketing > New lead", "type": "create_opportunity",
         "attributes": {"type": "create_opportunity", "pipeline_id": mk["id"],
                        "pipeline_stage_id": mk["stages"]["New lead"], "opportunity_name": "{{contact.name}}",
                        "opportunity_source": "UTG Contact Form", "monetary_value": "", "opportunity_status": "open",
                        "allow_backward": False, "fields": []}},
        email("Email: Welcome to UTG", "Welcome to UTG",
              ["Hi {{contact.first_name}},", "Thanks for reaching out to Unified Technologies Group. "
               "We received your request and someone from our team will be in touch shortly.",
               "Talk soon,<br>The UTG team"]),
        {"id": nid(), "name": "Wait 2 days", "type": "wait",
         "attributes": {"type": "time", "startAfter": {"type": "days", "value": 2, "when": "after"},
                        "name": "Wait 2 days", "cat": "", "timePeriodInputMode": "standard",
                        "unitInputMode": "standard", "isHybridAction": True, "hybridActionType": "wait",
                        "convertToMultipath": False, "transitions": []}},
        email("Email: Following up", "Following up",
              ["Hi {{contact.first_name}},", "Just following up on your request. "
               "Reply to this email or book a quick call and we'll take it from there.", "The UTG team"]),
    ])
    branches = [
        {"id": yes, "order": 0, "name": "Replied or booked (goal)", "type": "if_else", "parent": cond,
         "parentKey": cond, "cat": "conditions", "sibling": [no], "comments": [], "nodeType": "branch-yes",
         "next": goal[0]["id"], "attributes": {"if": False, "conditionName": "Condition", "operator": "and",
                                               "branches": []}},
        {"id": no, "order": 1, "name": "New form lead", "type": "if_else", "parent": cond, "parentKey": cond,
         "cat": "conditions", "sibling": [yes], "comments": [], "nodeType": "branch-no", "next": main[0]["id"],
         "attributes": {"else": True}}]
    return [top, *branches, *goal, *main]


def nurture_steps() -> list[dict]:
    return chain("", [
        {"id": nid(), "name": "Add tag nurture", "type": "add_contact_tag", "attributes": {"tags": ["nurture"]}},
        email("Email: Staying in touch", "Staying in touch",
              ["Hi {{contact.first_name}},", "Thanks again for considering UTG. The timing wasn't right this time, "
               "and that's completely fine. We'll share useful IT tips now and then, and we're here whenever "
               "you're ready.", "The UTG team"]),
    ])


def trigger(a: Agency, wid: str, ttype: str, name: str, conditions: list[dict], first: str) -> str:
    body = {"type": ttype, "name": name, "masterType": "highlevel", "schedule_config": {}, "conditions": conditions,
            "actions": [{"workflow_id": wid, "type": "add_to_workflow"}], "workflowId": wid, "workflow_id": wid,
            "location_id": LOC, "targetActionId": first}
    res = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=body)
    tid = res.get("id")
    a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{tid}", body={**body, "id": tid})
    return tid


def new_flow(a: Agency, name: str) -> str:
    old = next((w for w in a.workflows(LOC) if w["name"] == name), None)
    if old:
        sys.exit(f"{name} already exists ({old['id']}): run cleanup first")
    res = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": name, "status": "draft"})
    return res.get("id") or res.get("_id")


def put(a: Agency, wid: str, name: str, steps: list[dict], **settings) -> dict:
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={
        "name": name, "version": a.workflow(LOC, wid).get("version", 1), "status": "draft", "allowMultiple": True,
        "workflowData": {"templates": steps}, **settings})
    time.sleep(3)
    return a.workflow(LOC, wid)


def flows(a: Agency, m: dict) -> None:
    for t in (TAG, "nurture"):
        try:
            a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": t})
        except Exception:  # noqa: BLE001  (already there)
            pass
    wid = new_flow(a, WELCOME)
    m["workflow:" + WELCOME] = wid
    MADE.write_text(json.dumps(m, indent=1))
    placeholder = nid()
    t_form = trigger(a, wid, "form_submission", "Form Submitted - ZZ DEMO UTG Contact Form",
                     [{"operator": "is-any-of", "field": "form.id", "value": [m["form"]], "title": "Form is",
                       "type": "string"}], placeholder)
    t_reply = trigger(a, wid, "customer_reply", "Contact Replied (goal)", [], placeholder)
    t_booked = trigger(a, wid, "customer_appointment", "Appointment Booked (goal)",
                       [{"operator": "is-any-of", "field": "contactMode", "value": ["contact"], "type": "input"}],
                       placeholder)
    m["triggers:" + WELCOME] = [t_form, t_reply, t_booked]
    steps = welcome_steps(m, t_reply, t_booked)
    for tid in (t_form, t_reply, t_booked):
        tr = next(t for t in a.triggers(LOC, wid) if t["id"] == tid)
        a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{tid}", body={**tr, "targetActionId": steps[0]["id"]})
    got = put(a, wid, WELCOME, steps, stopOnResponse=True)
    print(f"   ✓ {WELCOME} {wid}: {got['status']}, {len(got['workflowData']['templates'])} steps, "
          f"stopOnResponse={got.get('stopOnResponse')}, triggers {[(t['type'], t.get('active')) for t in a.triggers(LOC, wid)]}")
    MADE.write_text(json.dumps(m, indent=1))

    wid2 = new_flow(a, NURTURE)
    m["workflow:" + NURTURE] = wid2
    steps2 = nurture_steps()
    sl = m["pipeline:ZZ DEMO - UTG Sales"]["id"]
    t_lost = trigger(a, wid2, "opportunity_status_changed", "Sales opportunity Lost",
                     [{"operator": "==", "field": "opportunity.pipelineId", "value": sl, "title": "In pipeline",
                       "type": "select"},
                      {"operator": "==", "field": "opportunity.status", "value": "lost", "title": "Moved to status",
                       "type": "select", "id": "moved-to-status"}], steps2[0]["id"])
    m["triggers:" + NURTURE] = [t_lost]
    got = put(a, wid2, NURTURE, steps2)
    print(f"   ✓ {NURTURE} {wid2}: {got['status']}, {len(got['workflowData']['templates'])} steps, "
          f"triggers {[(t['type'], t.get('active'), [c.get('value') for c in t.get('conditions') or []]) for t in a.triggers(LOC, wid2)]}")
    MADE.write_text(json.dumps(m, indent=1))


def cleanup(a: Agency, m: dict) -> None:
    for k, v in m.items():
        if k.startswith("workflow:"):
            for t in a.triggers(LOC, v):
                a.call("DELETE", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}")
            a.call("DELETE", BACKEND, f"/workflow/{LOC}/{v}")
            print(f"   deleted {k} {v}")
    for k, v in m.items():
        if k.startswith("pipeline:"):
            a.call("DELETE", SERVICES, f"/opportunities/pipelines/{v['id']}", params={"locationId": LOC})
            print(f"   deleted {k}")
    if m.get("form"):
        a.call("DELETE", BACKEND, f"/forms/{m['form']}")
        print("   deleted form")
    if m.get("custom_field"):
        a.call("DELETE", SERVICES, f"/locations/{LOC}/customFields/{m['custom_field']}")
        print("   deleted custom field")
    if m.get("email_template"):
        a.call("DELETE", SERVICES, f"/emails/builder/{LOC}/{m['email_template']}")
        print("   deleted email template")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["flows", "cleanup"])
    args = ap.parse_args()
    a = Agency()
    raw = a.call

    def call(*x, **k):  # retry transient 5xx
        for i in range(5):
            try:
                return raw(*x, **k)
            except Exception as e:  # noqa: BLE001
                if " 5" not in f" {getattr(e, 'status', '')}" and "503" not in str(e) and "502" not in str(e):
                    raise
                time.sleep(3 * (i + 1))
        return raw(*x, **k)
    a.call = call
    if a.location(LOC)["name"] != "Pool Profits":
        sys.exit("wrong sub-account")
    m = json.loads(MADE.read_text())
    flows(a, m) if args.mode == "flows" else cleanup(a, m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
