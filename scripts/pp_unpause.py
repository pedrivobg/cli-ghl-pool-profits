#!/usr/bin/env python3
"""Republish the workflows a GHL scheduled pause put in draft (`paused: workflow-scheduled-pause`), and only those
(= the account's state before the pause). YardSpring 5/12 → Val 15/12 "republish yardspring".

    python3 scripts/pp_unpause.py <location id>            # plan
    python3 scripts/pp_unpause.py <location id> --apply    # backup + publish
Run pp_call_check.py --quiet afterwards.
While the pause config is active (backend GET /workflow/{loc}/scheduled-pause/config) the PUT gives 422 "Cannot update
workflow which is scheduled paused": DELETE …/scheduled-pause/config/{id} first (backup the config). The pause may be
the client's own (YardSpring: Joe, 5/12→18/12): ask before removing it.
"""
from __future__ import annotations

import argparse
import json
import time

from _common import ROOT, load_dotenv
from cli_anything.gohighlevel.utils.agency import BACKEND, Agency, slugify


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("loc")
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    load_dotenv()
    a = Agency()
    loc = args.loc
    bdir = ROOT / "backup" / slugify(a.location(loc).get("name", loc))
    todo = []
    for w in a.workflows(loc):
        if w.get("status") != "draft":
            continue
        full = a.workflow(loc, w["id"])
        if full.get("paused") == "workflow-scheduled-pause":
            todo.append(full)
    print(f"{len(todo)} paused by schedule")
    for live in todo:
        print(("PUBLISH " if args.apply else "would publish ") + live["name"])
        if not args.apply:
            continue
        bdir.mkdir(parents=True, exist_ok=True)
        (bdir / f"workflow-{live['_id']}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live))
        a.call("PUT", BACKEND, f"/workflow/{loc}/{live['_id']}", body={
            "name": live["name"], "version": live.get("version", 1), "status": "published",
            "parentId": live.get("parentId"), "workflowData": {"templates": live["workflowData"]["templates"]}})
    if args.apply:
        time.sleep(3)
        st = [a.workflow(loc, w["_id"]) for w in todo]
        bad = [w["name"] for w in st if w["status"] != "published"]
        print("not published:", bad or "none")
        print("still paused flag:", sum(1 for w in st if w.get("paused")))


if __name__ == "__main__":
    main()
