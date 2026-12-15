#!/usr/bin/env python3
"""Pool Duck franchise (sub-account "Pool Duck" VpRdADKTSUn7nIYzxGGn, Pool Profits agency), "Tier 6 - Booking and Reminders".

The two reminder waits counted from the booking ("Wait 1 Days" / "Wait 2 Hours" after entry), so a call booked < 1 day
out got "your call is tomorrow" AFTER the call (Will Soto, 11-12/12). Pedro OK 15/12. Turns them into appointment waits
(1 day / 2 hours BEFORE the appointment start), same format as the Snapshot "Appointment Confirmation/Reminders":
appointmentCondition "skip" = when that moment already passed, skip the messages until the next wait.

  python3 scripts/pdf_reminder_timing.py [--apply]
"""
from __future__ import annotations

import json
import sys
import time

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, Agency  # noqa: E402
import pp_review_fix as r  # noqa: E402

LOC = "VpRdADKTSUn7nIYzxGGn"
WID = "9e278adb-4d79-4ff4-a90b-104eb79281a0"
WAITS = {"b39ebd8d": ("Wait until 1 day before the call", 1440, {"months": 0, "days": 1, "hours": 0, "minutes": 0}),
         "329b430d": ("Wait until 2 hours before the call", 120, {"months": 0, "days": 0, "hours": 2, "minutes": 0})}


def patch(tpl: list[dict]) -> int:
    n = 0
    for s in tpl:
        key = s["id"][:8]
        if key in WAITS and s.get("type") == "wait":
            name, mins, dist = WAITS[key]
            at = s["attributes"]
            for k in ("startAfter", "timePeriodInputMode", "unitInputMode"):
                at.pop(k, None)
            at.update({"type": "appointment", "name": name,
                       "appointmentStartAfter": {"when": "before", "type": "minutes", "value": mins, "distributed": dist},
                       "appointmentCondition": "skip"})
            s["name"] = name
            n += 1
    # pre-existing builder inconsistency the PUT now rejects: the node's parentKey must be the node whose "next" is it
    by = {x["id"]: x for x in tpl}
    for x in tpl:
        nxt = x.get("next")
        if isinstance(nxt, str) and nxt in by and by[nxt].get("parentKey") != x["id"]:
            print("fix parentKey of", by[nxt].get("name"), str(by[nxt].get("parentKey"))[:8], "->", x["id"][:8])
            by[nxt]["parentKey"] = x["id"]
    return n


def main() -> int:
    a = Agency()
    live = r.read(a, LOC, WID)
    tpl = json.loads(json.dumps(live["workflowData"]["templates"]))
    n = patch(tpl)
    for s in tpl:
        if s["id"][:8] in WAITS:
            print(s["id"][:8], s["name"], json.dumps(s["attributes"].get("appointmentStartAfter")))
    if n != 2:
        print("expected 2 wait steps, found", n); return 1
    if "--apply" not in sys.argv:
        return 0
    bdir = ROOT / "backup" / "pool-duck-franquia"; bdir.mkdir(parents=True, exist_ok=True)
    (bdir / f"workflow-{WID}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live))
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{WID}", body={
        "name": live["name"], "version": live.get("version", 1), "status": live["status"],
        "parentId": live.get("parentId"), "workflowData": {"templates": tpl}})
    time.sleep(3)
    got = r.read(a, LOC, WID)
    gt = {s["id"][:8]: s for s in got["workflowData"]["templates"]}
    ok = all(gt[k]["attributes"].get("type") == "appointment" for k in WAITS) and got["status"] == live["status"] \
        and len(gt) == len(tpl) and got.get("allowMultiple") == live.get("allowMultiple")
    print("applied", "OK" if ok else "CHECK", got["status"], "re-entry", got.get("allowMultiple"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
