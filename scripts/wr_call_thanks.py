#!/usr/bin/env python3
"""Wrigley's: the Ads and LSA call lines also send the "Thanks for calling" SMS (Frank's 90-day report, 11/12).

    python3 scripts/wr_call_thanks.py plan
    python3 scripts/wr_call_thanks.py apply

Live 14/12: only "Incoming Call To Pipeline" (GBP line 320-6188) ends with Wait 1 h → SMS "Thanks for calling…".
"AdWords Call In - New Lead" (489-0658) and "Google LSA Call In - New Lead" (744-7750) stop at the task. This appends the
same two steps (same wait, same text) to the end of both. GET + backup before PUT; status / re-entry / trigger kept.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
import uuid

from _common import ROOT, load_dotenv
from pp_review_fix import read

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

LOC = "NwHaw9wVRRVZtSLAqcfe"
SRC = "Incoming Call To Pipeline"
TARGETS = ["AdWords Call In - New Lead", "Google LSA Call In - New Lead"]
BDIR = ROOT / "backup" / "wrigleys-pool-co"


def tail(src: list[dict]) -> list[dict]:
    sms = next(s for s in src if s["type"] == "sms" and "Thanks for calling" in s["attributes"].get("body", ""))
    wait = next(s for s in src if s["id"] == sms["parentKey"])
    return [copy.deepcopy(wait), copy.deepcopy(sms)]


def extend(tpl: list[dict], two: list[dict]) -> list[dict] | None:
    if any(s["type"] == "sms" and "Thanks for calling" in s["attributes"].get("body", "") for s in tpl):
        return None
    tpl = copy.deepcopy(tpl)
    last = next(s for s in tpl if not s.get("next"))
    w, m = copy.deepcopy(two)
    w["id"], m["id"] = str(uuid.uuid4()), str(uuid.uuid4())
    w["parentKey"], w["next"], w["order"] = last["id"], m["id"], len(tpl)
    m["parentKey"], m["order"] = w["id"], len(tpl) + 1
    m.pop("next", None)
    last["next"] = w["id"]
    return tpl + [w, m]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["plan", "apply"])
    args = p.parse_args()
    load_dotenv()
    a = Agency()
    if not a.location(LOC)["name"].startswith("Wrigley"):
        sys.exit("sub-conta errada")
    fl = {w["name"]: w["id"] for w in a.workflows(LOC)}
    two = tail(read(a, LOC, fl[SRC])["workflowData"]["templates"])
    bad = 0
    for name in TARGETS:
        wid = fl[name]
        live = read(a, LOC, wid)
        tpl = extend(live["workflowData"]["templates"], two)
        print(f"   {name}: {'já tem o SMS' if tpl is None else f'+ Wait 1 h + SMS ({len(tpl)} passos)'}")
        if tpl is None or args.mode != "apply":
            continue
        BDIR.mkdir(parents=True, exist_ok=True)
        (BDIR / f"workflow-{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live))
        trs0 = [t for t in a.triggers(LOC, wid) if not t.get("deleted")]
        a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": live["name"], "version": live.get("version", 1),
                                                             "status": live["status"], "parentId": live.get("parentId"),
                                                             "workflowData": {"templates": tpl}})
        time.sleep(4)
        got = read(a, LOC, wid)
        t2 = got["workflowData"]["templates"]
        trs = [t for t in a.triggers(LOC, wid) if not t.get("deleted")]
        ids = {s["id"] for s in t2}
        ok = len(t2) == len(tpl) and got["status"] == live["status"] and \
            got.get("allowMultiple") == live.get("allowMultiple") and \
            all(s.get("next") in ids for s in t2 if s.get("next")) and \
            len(trs) == len(trs0) and all(t.get("active") for t in trs) and t2[-1]["type"] == "sms"
        bad += not ok
        print(f"      {'✓' if ok else '✗ VERIFICAR'} {got['status']} · re-entry {got.get('allowMultiple')} · "
              f"{len(t2)} passos · gatilhos {len(trs)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
