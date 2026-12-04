#!/usr/bin/env python3
"""Won leads per client in the last N days (Val 4/12: "make sure every client is happy"). Read-only.

    python3 scripts/pp_won_report.py [--days 14] [--agency poolprofits]

A card counts as won when it is in a stage whose name has "Won" OR has status "won", and it got there inside the window
(lastStageChangeAt / lastStatusChangeAt). Also prints how many new cards (leads) were created in the window.
"""
from __future__ import annotations

import argparse
import datetime as dt
import time

from _common import Agency, load_dotenv
from cli_anything.gohighlevel.utils.agency import SERVICES

SKIP = ("test", "snapshot", "sample", "master", "billing only", "portal", "franchising", "hq", "marketplace",
        "pool profits", "(sales)")


def opps(a: Agency, lid: str) -> list[dict]:
    out, page = [], 1
    while page <= 30:
        r = a.call("GET", SERVICES, "/opportunities/search", params={"location_id": lid, "limit": 100, "page": page})
        rows = r.get("opportunities", [])
        out += rows
        if len(rows) < 100:
            break
        page += 1
        time.sleep(0.2)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14)
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=args.days)).isoformat()
    rows = []
    for loc in sorted(a.locations(), key=lambda x: x["name"]):
        n = loc["name"]
        if any(s in n.lower() for s in SKIP):
            continue
        try:
            pipes = a.pipelines(loc["id"])
            won_stages = {s["id"] for p in pipes for s in p.get("stages", []) if "won" in s["name"].lower()}
            ops = opps(a, loc["id"])
        except Exception as e:  # noqa: BLE001
            print(f"{n}: ERROR {str(e)[:80]}")
            continue
        won = [o for o in ops if (o.get("pipelineStageId") in won_stages and (o.get("lastStageChangeAt") or "") >= since)
               or (o.get("status") == "won" and (o.get("lastStatusChangeAt") or o.get("updatedAt") or "") >= since)]
        new = [o for o in ops if (o.get("createdAt") or "") >= since]
        rows.append((n, len(won), len(new), [o.get("name") for o in won][:6]))
    for n, w, c, names in sorted(rows, key=lambda r: (-r[1], r[0])):
        print(f"{n}\t{w}\t{c}\t{', '.join(x or '?' for x in names)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
