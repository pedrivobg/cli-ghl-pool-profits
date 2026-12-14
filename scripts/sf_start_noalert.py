#!/usr/bin/env python3
"""Stay Fresh: a START reply (opt back in) is not a lead and does not alert the owner (Pedro 14/12).

    python3 scripts/sf_start_noalert.py plan
    python3 scripts/sf_start_noalert.py apply

Pedro's live test 11/12: STOP → DND, no card, no alert (sf_stop_guard + DND). START → the owner got
"New text… START" from "Inbound SMS - Notify Owner" (no word check there), and START was not in the STOP guard words.
- "Drain & Wash Campaign - Replies" / "SMS Customer Reply to pipeline": the "STOP reply?" if/else gets "start,unstop"
  in its is-any-of list (same node ids, only the value changes).
- "Inbound SMS - Notify Owner": the single alert step is wrapped in the same "STOP reply?" if/else
  (sf_stop_guard.wrap) with the opt-out words + start/unstop → those replies end silently; every other text alerts.
GET + backup before each PUT (sf_campaign_replies.put); status, re-entry and trigger target are checked after.
"""
from __future__ import annotations

import argparse
import sys

import sf_stop_guard as g
from _common import load_dotenv
from pp_lead_alerts import retarget
from pp_review_fix import read
from pp_source_tags import refs_ok
from sf_campaign_replies import DW, LOC, REPLY, put

from cli_anything.gohighlevel.utils.agency import Agency

EXTRA = ["start", "unstop"]
OWNER = "Inbound SMS - Notify Owner"
g.WORDS = ",".join(g.WORDS.split(",") + EXTRA)


def add_words(tpl: list[dict]) -> bool:
    changed = False
    for s in tpl:
        if s.get("name") != g.NAME or s["type"] != "if_else":
            continue
        for b in s["attributes"].get("branches") or []:
            for sg in b.get("segments") or []:
                for c in sg["conditions"]:
                    if c.get("conditionOperator") == "is-any-of":
                        words = c["conditionValue"].split(",")
                        new = [w for w in EXTRA if w not in words]
                        if new:
                            c["conditionValue"] = ",".join(words + new)
                            changed = True
    return changed


def check(a: Agency, wid: str, live: dict, got: dict, first: str) -> bool:
    trs = [t for t in a.triggers(LOC, wid) if not t.get("deleted")]
    t2 = got["workflowData"]["templates"]
    ok = refs_ok(t2) and got["status"] == live["status"] and got.get("allowMultiple") == live.get("allowMultiple") \
        and all(t.get("targetActionId") == first and t.get("active") for t in trs)
    words = [c["conditionValue"] for s in t2 if s.get("name") == g.NAME and s["type"] == "if_else"
             for b in s["attributes"].get("branches") or [] for sg in b.get("segments") or []
             for c in sg["conditions"] if c.get("conditionOperator") == "is-any-of"]
    ok = ok and bool(words) and all("start" in w.split(",") for w in words)
    print(f"      {'✓' if ok else '✗ VERIFICAR'} {got['status']} · re-entry {got.get('allowMultiple')} · "
          f"{len(t2)} nós · gatilhos {len(trs)}")
    return ok


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["plan", "apply"])
    args = p.parse_args()
    load_dotenv()
    a = Agency()
    if not a.location(LOC)["name"].startswith("Stay Fresh"):
        sys.exit("sub-conta errada")
    flows = {w["name"]: w["id"] for w in a.workflows(LOC)}
    bad = 0
    for name in (DW, REPLY):
        live = read(a, LOC, flows[name])
        tpl = [dict(s) for s in __import__("json").loads(__import__("json").dumps(live["workflowData"]["templates"]))]
        changed = add_words(tpl)
        print(f"   {name}: {'+ start,unstop' if changed else 'já tem start'}")
        if changed and args.mode == "apply":
            bad += not check(a, flows[name], live, put(a, flows[name], live, tpl), tpl[0]["id"])
    live = read(a, LOC, flows[OWNER])
    tpl = g.wrap(live["workflowData"]["templates"])
    print(f"   {OWNER}: {'já feito' if tpl is None else f'if/else + {len(tpl) - 3} passo(s)'}")
    if tpl is not None and args.mode == "apply":
        got = put(a, flows[OWNER], live, tpl)
        retarget(a, LOC, flows[OWNER], tpl[0]["id"])
        bad += not check(a, flows[OWNER], live, read(a, LOC, flows[OWNER]), tpl[0]["id"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
