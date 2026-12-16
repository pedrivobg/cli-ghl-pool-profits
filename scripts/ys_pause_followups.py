#!/usr/bin/env python3
"""YardSpring (Joe 16/12, Basecamp 10612625213; Val ClickUp 2kyd9h1f-4434): pause every automated customer follow-up,
keep only the intake (card, alerts to Joe, first thank-you text). Joe's own scheduled pause (5/12->18/12) was removed
16/12 13:51 UTC and everything went live again. Moves the follow-up workflows to draft (GET + backup first).
    python3 scripts/ys_pause_followups.py [--apply] [--undo]   # --undo republishes the same list
"""
from __future__ import annotations
import argparse, json, time
from _common import ROOT, load_dotenv
from cli_anything.gohighlevel.utils.agency import Agency, BACKEND

LOC = "FpRTQZR56xwp1Wg5NQCq"
FOLLOWUPS = ["No Response Follow-up", "Quote Sent Follow-up", "No-Show Follow-up", "Reactivation Campaign - Email",
             "Reactivation Campaign - SMS", "Review Request", "Review Response - Negative", "Review Response - Positive",
             "Won Stage", "Lost Stage"]


def main() -> None:
    p = argparse.ArgumentParser(); p.add_argument("--apply", action="store_true"); p.add_argument("--undo", action="store_true")
    args = p.parse_args(); load_dotenv(); a = Agency()
    want = "published" if args.undo else "draft"
    bdir = ROOT / "backup" / "yardspring-pools"; bdir.mkdir(parents=True, exist_ok=True)
    by = {w["name"]: w for w in a.workflows(LOC)}
    for name in FOLLOWUPS:
        w = by.get(name)
        if not w:
            print("MISSING", name); continue
        live = a.workflow(LOC, w.get("id") or w["_id"])
        if live["status"] == want:
            print("ok", want, name); continue
        print(("SET " if args.apply else "would set ") + f"{want}: {name}")
        if not args.apply:
            continue
        (bdir / f"workflow-{live['_id']}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live))
        a.call("PUT", BACKEND, f"/workflow/{LOC}/{live['_id']}", body={
            "name": live["name"], "version": live.get("version", 1), "status": want,
            "parentId": live.get("parentId"), "workflowData": {"templates": live["workflowData"]["templates"]}})
    if args.apply:
        time.sleep(4)
        for name in FOLLOWUPS:
            w = by.get(name)
            if w:
                print(a.workflow(LOC, w.get("id") or w["_id"])["status"], name)


if __name__ == "__main__":
    main()
