#!/usr/bin/env python3
"""Pool Duck East Orlando: postcard tracking line (689) 308-1175 ("Postcard Tracking", bought by Frank 29/12).

    GHL_AGENCY=poolduck python3 scripts/pd_eo_postcard_line.py plan|apply

East Orlando has no IVR: the main line (689) 350-4006 rings Luis's user (linkedUser). A new number comes with no user
and no forwarding, so a call to it rings nobody. apply:
1. forwards the postcard line to Luis's cell (the phone on his user), like the other single-owner lines;
2. creates "Postcard Call - Tag" (same as Lakewood Ranch: Call Status, inbound, In Phone Number = the line → tag
   `postcard`), so postcard calls are counted apart from the form leads ("Postcard - Tag").
The account's generic "Answered / Missed Incoming Call To Pipeline" have no number filter and keep running for it.
GET + backup in backup/pool-duck-east-orlando/ before every write; re-reads at the end.
"""
from __future__ import annotations

import json
import sys
import time
import uuid

from _common import ROOT, load_dotenv
from pp_source_tags import refs_ok

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC, LINE, USER = "m2glhRgphyM7uXh4Rc8u", "+16893081175", "BjM7yUTmnomeYqNqnkee"
FLOW, TAG = "Postcard Call - Tag", "postcard"
BDIR = ROOT / "backup" / "pool-duck-east-orlando"


def twilio(a: Agency) -> dict:
    return a.get(BACKEND, "/phone-system/twilio-accounts", {"entityId": LOC, "entityType": "LOCATION"}) or {}


def main() -> int:
    apply = sys.argv[1:2] == ["apply"]
    load_dotenv()
    a = Agency()
    if a.location(LOC)["name"] != "Pool Duck East Orlando":
        sys.exit("sub-conta errada")
    cell = a.call("GET", SERVICES, f"/users/{USER}").get("phone")
    tw = twilio(a)
    fwd = (tw.get("forwardingNumbers") or {}).get(LINE)
    print(f"   {LINE} encaminha: {fwd or '—'} → {cell}")
    if apply and fwd != cell:
        BDIR.mkdir(parents=True, exist_ok=True)
        (BDIR / f"twilio-accounts-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(tw))
        a.call("POST", BACKEND, f"/phone-system/twilio-accounts?locationId={LOC}", body={"number": LINE, "forwardingNumber": cell})
    flows = {w["name"]: w["id"] for w in a.workflows(LOC)}
    print(f"   {FLOW}: {'já existe' if FLOW in flows else 'novo'}")
    if apply and FLOW not in flows:
        try:
            a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": TAG})
        except Exception:  # noqa: BLE001 — already exists
            pass
        tpl = [{"id": str(uuid.uuid4()), "order": 0, "name": f"Add Tag {TAG}", "type": "add_contact_tag",
                "attributes": {"tags": [TAG], "type": "add_contact_tag"}}]
        res = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": FLOW, "parentId": None, "status": "draft"})
        wid = res.get("id") or res.get("_id")
        a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": FLOW, "version": 1, "status": "draft", "parentId": None,
                                                             "allowMultiple": True, "workflowData": {"templates": tpl}})
        t = {"type": "call_status", "name": "Call Details", "masterType": "highlevel", "schedule_config": {},
             "conditions": [
                 {"field": "message.direction", "operator": "==", "value": "inbound", "title": "Call Direction", "type": "select"},
                 {"field": "inbound_number", "operator": "contains-any", "id": "inbound-twilio-number", "value": [LINE],
                  "title": "In Phone Number", "type": "multiselect"}],
             "workflowId": wid, "workflow_id": wid, "location_id": LOC,
             "actions": [{"workflow_id": wid, "type": "add_to_workflow"}], "targetActionId": tpl[0]["id"]}
        r = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=t)
        a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{r['id']}", body={**t, "id": r["id"]})
        live = a.workflow(LOC, wid)
        a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={
            "name": live["name"], "version": live.get("version", 1), "status": "published", "parentId": None,
            "allowMultiple": True, "workflowData": {"templates": live["workflowData"]["templates"]}})
        flows[FLOW] = wid
    if not apply:
        return 0
    time.sleep(5)
    got_fwd = (twilio(a).get("forwardingNumbers") or {}).get(LINE)
    wid = flows[FLOW]
    w = a.workflow(LOC, wid)
    trs = [x for x in a.triggers(LOC, wid) if not x.get("deleted")]
    on = [v for x in trs for c in x.get("conditions") or [] if c.get("field") == "inbound_number" for v in c.get("value") or []]
    ok = got_fwd == cell and w["status"] == "published" and refs_ok(w["workflowData"]["templates"]) and len(trs) == 1 \
        and trs[0].get("active") and on == [LINE]
    print(f"   {'✓' if ok else '✗ VERIFICAR'} encaminha {got_fwd} · {FLOW} [{wid}] {w['status']} · gatilho {on}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
