#!/usr/bin/env python3
"""Sparkling Clear: ring time of Bob's phone in the "IVR SPAM Detection" (Frank 7/12: 10 s → 25 s; Brent AMYX
"it kept hanging up"). GET + backup, change only `timeout` of the ivr_connect_call step, re-read.

    python3 scripts/sc_ivr_ring.py [--seconds 25] [--apply]
"""
from __future__ import annotations

import argparse
import json
import time

from _common import ROOT, load_dotenv

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

LOC, WF = "G9jACRTK8rh04j29ZTQf", "e3e9ed5f-06aa-4ebd-8aff-02402beeab01"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=25)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    live = a.workflow(LOC, WF)
    tpl = json.loads(json.dumps(live["workflowData"]["templates"]))
    steps = [s for s in tpl if s.get("type") == "ivr_connect_call"]
    for s in steps:
        print(f"{s['name']}: {s['attributes'].get('timeout')} s → {args.seconds} s")
        s["attributes"]["timeout"] = args.seconds
    if not args.apply:
        return 0
    bdir = ROOT / "backup" / "sparkling-clear"
    bdir.mkdir(parents=True, exist_ok=True)
    trs = [t for t in a.triggers(LOC, WF) if not t.get("deleted")]
    (bdir / f"workflow-{WF}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(
        json.dumps({"workflow": live, "triggers": trs}))
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{WF}", body={
        "name": live["name"], "version": live.get("version", 1), "status": live["status"],
        "parentId": live.get("parentId"), "allowMultiple": live.get("allowMultiple", True),
        "workflowData": {"templates": tpl}})
    time.sleep(4)
    got = a.workflow(LOC, WF)
    t2 = [s["attributes"].get("timeout") for s in got["workflowData"]["templates"] if s.get("type") == "ivr_connect_call"]
    users = [s["attributes"].get("users") for s in got["workflowData"]["templates"] if s.get("type") == "ivr_connect_call"]
    ok = got["status"] == live["status"] and t2 == [args.seconds] * len(steps) and len(got["workflowData"]["templates"]) == len(tpl)
    print(("✓" if ok else "✗ VERIFICAR"), got["status"], "v", got.get("version"), "timeout", t2, "users", users)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
