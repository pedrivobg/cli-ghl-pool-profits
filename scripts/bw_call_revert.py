#!/usr/bin/env python3
"""Blissful Waters: undo bw_call_routing.py (Sequential Call Routing back to draft = line forwards straight to eVoice).

31/12 test call: Jason's iPhone call screening ("record your name and reason for calling") answers the ring, so the
IVR sees "completed" and never goes on to the eVoice line nor tags the missed call. Turn it back on
(bw_call_routing.py --apply) only after Jason's screening is off and a test call passes.

    python3 scripts/bw_call_revert.py [--apply]
"""
import json
import sys
import time

from _common import ROOT, load_dotenv
from bw_call_routing import LOC, WF

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency


def lines(a):
    for n in a.call("GET", SERVICES, f"/phone-system/numbers/location/{LOC}").get("numbers", []):
        print("  line", n["phoneNumber"][-4:], "fwd", (n.get("forwardingNumber") or "")[-4:], "svc", n.get("inboundCallService"))


def main():
    load_dotenv()
    a = Agency()
    live = a.workflow(LOC, WF)
    print(live["name"], live["status"])
    lines(a)
    if "--apply" not in sys.argv:
        return
    d = ROOT / "backup" / "blissful-waters-pool-care"
    d.mkdir(parents=True, exist_ok=True)
    st = time.strftime("%Y%m%d-%H%M%S")
    (d / f"workflow-{WF}-{st}.json").write_text(json.dumps(live))
    (d / f"triggers-{WF}-{st}.json").write_text(json.dumps(a.triggers(LOC, WF)))
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{WF}", body={
        "name": live["name"], "version": live.get("version", 1), "status": "draft", "parentId": live.get("parentId"),
        "allowMultiple": True, "workflowData": live["workflowData"]})
    time.sleep(12)
    print("reread:", a.workflow(LOC, WF)["status"], [(t["type"], t.get("active")) for t in a.triggers(LOC, WF)])
    lines(a)


if __name__ == "__main__":
    main()
