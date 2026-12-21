#!/usr/bin/env python3
"""Puddle Jumper (CRM guide 21/12, M12 "timed right?" NO: "5 days for repair and install jobs please").

Review Request had one shared "Wait Before NPS Request" (14 days, 9-5 window) after the per-Won-stage waits
(Weekly 30 d, One Time 8 d, Construction 45 d) → the shared wait becomes 1 minute (window kept) and each branch carries
the full time: Weekly 44 d and Construction 59 d (same as before), One Time 5 d (asked). Step ids kept.

    python3 scripts/pj_review_timing.py            # plan
    python3 scripts/pj_review_timing.py --apply    # GET + backup in backup/puddle-jumper-pool-service-llc/, PUT, re-read
"""
from __future__ import annotations

import argparse
import copy
import json
import time

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, Agency  # noqa: E402

LOC = "OkwVYZUEbrfNYQLTG8uy"
BDIR = ROOT / "backup" / "puddle-jumper-pool-service-llc"
WANT = {"Weekly": ("days", 44), "One Time": ("days", 5), "Construction": ("days", 59)}
SHARED = "Wait Before NPS Request"


def plan(tpl: list) -> list[str]:
    by = {t["id"]: t for t in tpl}
    notes = []
    for t in tpl:
        if t["type"] == "wait" and t["attributes"].get("type") == "time":
            br = by.get(t.get("parent"), {}).get("name")
            if br in WANT:
                unit, val = WANT[br]
                sa = t["attributes"]["startAfter"]
                if (sa.get("type"), sa.get("value")) != (unit, val):
                    notes.append(f"{br}: {sa.get('value')} {sa.get('type')} → {val} {unit}")
                    sa.update(type=unit, value=val)
            if t["name"] == SHARED:
                sa = t["attributes"]["startAfter"]
                if (sa.get("type"), sa.get("value")) != ("minutes", 1):
                    notes.append(f"{SHARED}: {sa.get('value')} {sa.get('type')} → 1 minutes (window kept)")
                    sa.update(type="minutes", value=1)
    return notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    a = Agency()
    wid = next(w["id"] for w in a.workflows(LOC) if w["name"] == "Review Request")
    wf = a.workflow(LOC, wid)
    tpl = copy.deepcopy(wf["workflowData"]["templates"])
    notes = plan(tpl)
    print(f"Review Request ({wf['status']}): " + ("; ".join(notes) or "ok"))
    if not args.apply or not notes:
        return 0
    BDIR.mkdir(parents=True, exist_ok=True)
    (BDIR / f"workflow-{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(wf, ensure_ascii=False))
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={
        "name": wf["name"], "version": wf.get("version", 1), "status": wf["status"], "parentId": wf.get("parentId"),
        "allowMultiple": wf.get("allowMultiple", True), "workflowData": {"templates": tpl}})
    time.sleep(10)
    chk = a.workflow(LOC, wid)
    left = plan(copy.deepcopy(chk["workflowData"]["templates"]))
    ids = {t["id"] for t in wf["workflowData"]["templates"]} == {t["id"] for t in chk["workflowData"]["templates"]}
    ok = not left and ids and chk["status"] == wf["status"]
    print(f"   {'✓' if ok else '✗'} re-read: left={left} ids kept={ids} status={chk['status']}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
