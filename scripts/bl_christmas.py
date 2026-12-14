#!/usr/bin/env python3
"""Blue Lagoon: holiday auto-text while closed 12/21-12/27/2026 (Caila, Basecamp 10598566429, 14/12). Account US/Arizona.

    python3 scripts/bl_christmas.py test     # ZZ TEST copy (tag trigger, tags instead of SMS) on a ZZ TEST contact; deleted after
    python3 scripts/bl_christmas.py apply    # "Holiday Closed - Christmas 2026" published
    python3 scripts/bl_christmas.py native off|on   # built-in missed-call text (off 12/21, back on 12/28)

Triggers: SMS received (customer_reply type 2, no "spam" tag) and inbound missed call (busy/canceled/voicemail/no-answer).
If/else: month == "11" (GHL months start at 0) AND day_month >= "21" AND day_month <= "27" → the holiday SMS; else ends.
Re-entry off: each person gets the text once. Nothing else in the account is touched.
"""
from __future__ import annotations

import json
import sys
import time
import uuid

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency, GHLError  # noqa: E402
from ph_thanksgiving import cond, ifelse  # noqa: E402

LOC = "JJnmzad1jSExS24aAOjq"
NAME = "Holiday Closed - Christmas 2026"
TEXT = ("Hi, thanks for reaching out to Blue Lagoon Pool Management! Our office is closed for the holidays from Dec 21 "
        "through Dec 27 and reopens Monday, Dec 28. For emergencies, please email bluelagoonpm@gmail.com and we'll get "
        "back to you as soon as possible. Happy holidays!")
TEST_TAG = "zz test xmas"
BDIR = ROOT / "backup" / "blue-lagoon-pool-management"


def rng(lo: str, hi: str) -> list:
    return [cond("date_time", "month", "==", "11"), cond("date_time", "day_month", ">=", lo),
            cond("date_time", "day_month", "<=", hi)]


def template(test: bool) -> list:
    if test:  # first branch must be FALSE today (14/12), the second TRUE: proves >= and <= are honoured
        br = [("Closed 21-27 (should be false)", rng("21", "27")), ("Today 14-15 (should be true)", rng("14", "15"))]
    else:
        br = [("Closed Dec 21-27", rng("21", "27"))]
    nodes, bids, eid = ifelse("Closed for Christmas?", "", br, "Open - do nothing")
    nodes[0].pop("parentKey")
    nodes[0]["order"] = 0
    for i, b in enumerate(bids):
        s = str(uuid.uuid4())
        nodes[1 + i]["next"] = s
        if test:
            nodes.append({"id": s, "name": f"zz branch {i}", "type": "add_contact_tag", "order": 0, "parent": b,
                          "parentKey": b, "attributes": {"tags": [f"zz xmas branch {i}"], "type": "add_contact_tag"}})
        else:
            nodes.append({"id": s, "name": "SMS - Closed for the holidays", "type": "sms", "order": 0, "parent": b,
                          "parentKey": b, "attributes": {"body": TEXT, "attachments": []}})
    return nodes


def fix_else(nodes: list, test: bool) -> list:
    if not test:
        return nodes
    e = next(n for n in nodes if n.get("nodeType") == "branch-no")
    s = str(uuid.uuid4())
    e["next"] = s
    nodes.append({"id": s, "name": "zz else", "type": "add_contact_tag", "order": 0, "parent": e["id"],
                  "parentKey": e["id"], "attributes": {"tags": ["zz xmas else"], "type": "add_contact_tag"}})
    return nodes


def trig(a: Agency, wid: str, first: str, body: dict) -> None:
    t = {"masterType": "highlevel", "schedule_config": {}, "workflowId": wid, "workflow_id": wid, "location_id": LOC,
         "actions": [{"workflow_id": wid, "type": "add_to_workflow"}], "targetActionId": first, **body}
    r = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=t)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{r['id']}", body={**t, "id": r["id"]})


def build(a: Agency, test: bool) -> str:
    name = ("ZZ TEST " if test else "") + NAME
    if any(w["name"] == name for w in a.workflows(LOC)):
        sys.exit(f"already exists: {name}")
    res = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": name, "status": "draft"})
    wid = res.get("id") or res.get("_id")
    tpl = template(test)
    tpl = fix_else(tpl, test)
    live = a.workflow(LOC, wid)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": name, "version": live.get("version", 1),
           "status": "draft", "allowMultiple": False, "timezone": "account", "workflowData": {"templates": tpl}})
    first = tpl[0]["id"]
    if test:
        trig(a, wid, first, {"type": "contact_tag", "name": "zz test tag", "conditions": [
            {"operator": "index-of-true", "field": "tagsAdded", "value": TEST_TAG, "title": "Tag Added", "type": "select",
             "id": "tag-added"}]})
    else:
        trig(a, wid, first, {"type": "customer_reply", "name": "SMS received", "conditions": [
            {"operator": "==", "field": "message.type", "value": 2, "title": "Reply channel", "type": "select"},
            {"field": "contact.tags", "id": "doesnot-have-tag", "title": "Doesn't Have Tag", "type": "select",
             "operator": "index-of-false", "value": "spam"}]})
        trig(a, wid, first, {"type": "call_status", "name": "Missed inbound call", "conditions": [
            {"operator": "==", "field": "message.direction", "value": "inbound", "title": "Call Direction", "type": "select"},
            {"operator": "contains-any", "field": "call_status", "value": ["busy", "canceled", "voicemail", "no-answer"],
             "title": "Call status", "type": "multiselect"}]})
    live = a.workflow(LOC, wid)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": name, "version": live.get("version", 1),
           "status": "published", "allowMultiple": False, "timezone": "account",
           "workflowData": {"templates": live["workflowData"]["templates"]}})
    time.sleep(3)
    print(name, wid, a.workflow(LOC, wid).get("status"))
    return wid


def drop(a: Agency, wid: str) -> None:
    live = a.workflow(LOC, wid)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": live["name"], "version": live.get("version", 1),
           "status": "draft", "workflowData": {"templates": live["workflowData"]["templates"]}})
    a.call("DELETE", BACKEND, f"/workflow/{LOC}/{wid}")


def test(a: Agency) -> None:
    wid = build(a, True)
    c = a.call("POST", SERVICES, "/contacts/", body={"locationId": LOC, "firstName": "ZZ TEST", "lastName": "Xmas"})
    cid = (c.get("contact") or {})["id"]
    try:
        time.sleep(5)
        a.call("POST", SERVICES, f"/contacts/{cid}/tags", body={"tags": [TEST_TAG]})
        tags = []
        for _ in range(12):
            time.sleep(10)
            tags = (a.call("GET", SERVICES, f"/contacts/{cid}").get("contact") or {}).get("tags") or []
            if any(t.startswith("zz xmas ") for t in tags):
                break
        print("contact tags:", tags)
        ok = "zz xmas branch 1" in tags and "zz xmas branch 0" not in tags and "zz xmas else" not in tags
        print("RESULT", "PASS" if ok else "FAIL")
    finally:
        a.call("DELETE", SERVICES, f"/contacts/{cid}")
        drop(a, wid)
        print("cleaned: contact + ZZ TEST workflow deleted")


def native(a: Agency, on: bool) -> None:
    loc = a.call("GET", SERVICES, f"/locations/{LOC}").get("location") or {}
    BDIR.mkdir(parents=True, exist_ok=True)
    (BDIR / f"location-{time.strftime('%Y%m%d-%H%M')}.json").write_text(json.dumps(loc))
    a.call("PUT", SERVICES, f"/locations/{LOC}", body={"enableMissedCallText": on})
    time.sleep(3)
    print("enableMissedCallText =", (a.call("GET", SERVICES, f"/locations/{LOC}").get("location") or {}).get("enableMissedCallText"))


if __name__ == "__main__":
    ag = Agency()
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "test":
        test(ag)
    elif cmd == "apply":
        build(ag, False)
    elif cmd == "native":
        native(ag, sys.argv[2] == "on")
    else:
        print(__doc__)
