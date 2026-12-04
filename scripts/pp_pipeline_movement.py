#!/usr/bin/env python3
"""Is the client moving the pipeline? (Val 4/12, follow-up of pp_won_report). Read-only.

    python3 scripts/pp_pipeline_movement.py [--days 14] [--only "Simple,Stay Fresh"]

Per account: leads (cards created in the window) by current stage + status, cards moved to any stage in the window
(lastStageChangeAt), and the date of the most recent card in a Won stage / status won (ever).
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json

from _common import Agency, load_dotenv
from pp_won_report import SKIP, opps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--only", default="")
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=args.days)).isoformat()
    only = [s.strip().lower() for s in args.only.split(",") if s.strip()]
    out = []
    for loc in sorted(a.locations(), key=lambda x: x["name"]):
        n = loc["name"]
        if any(s in n.lower() for s in SKIP) or (only and not any(s in n.lower() for s in only)):
            continue
        try:
            pipes = a.pipelines(loc["id"])
            ops = opps(a, loc["id"])
        except Exception as e:  # noqa: BLE001
            print(f"{n}: ERROR {str(e)[:80]}")
            continue
        stage = {s["id"]: (p["name"], i, s["name"]) for p in pipes for i, s in enumerate(p.get("stages", []))}
        won_ids = {sid for sid, (_, _, sn) in stage.items() if "won" in sn.lower()}
        new = [o for o in ops if (o.get("createdAt") or "") >= since]
        by = collections.Counter()
        first = 0
        for o in new:
            pn, i, sn = stage.get(o.get("pipelineStageId"), ("?", -1, "?"))
            st = o.get("status") or "open"
            by[f"{pn} > {sn}" + ("" if st == "open" else f" [{st}]")] += 1
            first += i == 0 and st == "open"
        moved = [o for o in ops if (o.get("lastStageChangeAt") or "") >= since
                 and (o.get("lastStageChangeAt") or "")[:16] != (o.get("createdAt") or "")[:16]]
        wins = sorted([(o.get("lastStageChangeAt") if o.get("pipelineStageId") in won_ids else o.get("lastStatusChangeAt")) or ""
                       for o in ops if o.get("pipelineStageId") in won_ids or o.get("status") == "won"])
        lost = sum(1 for o in new if o.get("status") in ("lost", "abandoned"))
        row = dict(name=n, leads=len(new), still_first_stage=first, moved_any=len(moved), lost=lost,
                   last_won=(wins[-1][:10] if wins else None), won_total=len(wins), stages=dict(by.most_common()))
        out.append(row)
        print(f"{n}: leads {len(new)} | still 1st stage {first} | moved in window {len(moved)} | lost {lost} | "
              f"last won {row['last_won']} ({len(wins)} ever)")
        for k, v in by.most_common():
            print(f"    {v:3d} {k}")
    if args.json:
        json.dump(out, open(args.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
