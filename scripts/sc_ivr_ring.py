#!/usr/bin/env python3
"""Sparkling Clear: ring time of Bob's phone in the "IVR SPAM Detection" (Frank 7/12: 10 s → 25 s; Brent AMYX
"it kept hanging up"). GET + backup, change only `timeout` of the ivr_connect_call step, re-read.

    python3 scripts/sc_ivr_ring.py [--seconds 25] [--apply]
    python3 scripts/sc_ivr_ring.py --loc <loc> --wf <id or 8-char prefix> --slug <slug> [--apply]   # any account
    (8/12: Bahama Blue, Clear Pool, Pool Time, Sunwave, SwimReady 10 → 25 s, Frank approved). Only steps under
    --seconds are raised; users/numbers untouched.
"""
from __future__ import annotations

import argparse
import json
import time

from _common import ROOT, load_dotenv

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

LOC, WF = "G9jACRTK8rh04j29ZTQf", "e3e9ed5f-06aa-4ebd-8aff-02402beeab01"


def main() -> int:
    global LOC, WF
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=25)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--loc", default=LOC)
    ap.add_argument("--wf", default=WF)
    ap.add_argument("--slug", default="sparkling-clear")
    ap.add_argument("--only-below", type=int, default=None, help="only raise steps ringing less than N s (Sunwave: 15)")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    LOC, WF = args.loc, args.wf
    if len(WF) < 36:
        hits = [w for w in a.workflows(LOC) if (w.get("id") or w.get("_id", "")).startswith(WF)]
        assert len(hits) == 1, f"workflow {WF}: {len(hits)} hits"
        WF = hits[0].get("id") or hits[0]["_id"]
    live = a.workflow(LOC, WF)
    tpl = json.loads(json.dumps(live["workflowData"]["templates"]))
    print(live["name"], live["status"], WF)
    steps = [s for s in tpl if s.get("type") == "ivr_connect_call" and int(s["attributes"].get("timeout") or 0) < (args.only_below or args.seconds)]
    for s in steps:
        print(f"{s['name']}: {s['attributes'].get('timeout')} s → {args.seconds} s")
        s["attributes"]["timeout"] = args.seconds
    if not args.apply or not steps:
        return 0
    bdir = ROOT / "backup" / args.slug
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
    ids = {s["id"] for s in steps}
    t2 = [s["attributes"].get("timeout") for s in got["workflowData"]["templates"] if s["id"] in ids]
    users = [s["attributes"].get("users") for s in got["workflowData"]["templates"] if s["id"] in ids]
    ok = got["status"] == live["status"] and t2 == [args.seconds] * len(steps) and len(got["workflowData"]["templates"]) == len(tpl)
    print(("✓" if ok else "✗ VERIFICAR"), got["status"], "v", got.get("version"), "timeout", t2, "users", users)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
