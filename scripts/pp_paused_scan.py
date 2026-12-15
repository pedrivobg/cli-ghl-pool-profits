#!/usr/bin/env python3
"""Fleet scan of GHL "scheduled pause" configs (Automation settings → Pause workflows on dates), which move the
listed published workflows to draft (`paused: workflow-scheduled-pause`) until pauseEndTime and block any API publish
("Cannot update workflow which is scheduled paused"). YardSpring 5/12-18/12, set by the owner (Val 15/12).

    python3 scripts/pp_paused_scan.py            # GHL_AGENCY=poolduck|burchtech for the other agencies
API: GET/POST backend /workflow/{loc}/scheduled-pause/config, PUT/DELETE …/config/{id} (from the app's AutomationSettings).
"""
from __future__ import annotations

import sys
import time

from _common import load_dotenv
from cli_anything.gohighlevel.utils.agency import BACKEND, Agency


def configs(a: Agency, loc: str) -> list[dict]:
    for i in range(3):
        try:
            return a.call("GET", BACKEND, f"/workflow/{loc}/scheduled-pause/config").get("pauseConfigs") or []
        except Exception as e:  # noqa: BLE001
            if i == 2:
                raise
            time.sleep(3)
    return []


def main() -> None:
    load_dotenv()
    a = Agency()
    now = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    for loc in sorted(a.locations(), key=lambda l: l.get("name", "")):
        try:
            cs = configs(a, loc["id"])
        except Exception as e:  # noqa: BLE001
            print(f"ERR {loc.get('name')}: {str(e)[:120]}", file=sys.stderr)
            continue
        for c in cs:
            if c.get("isDeleted"):
                continue
            live = c.get("isActive") and c.get("pauseEndTime", "") > now
            print(f"{loc.get('name')} | {loc['id']} | {len(c.get('workflowIds', []))} wf | {c.get('pauseStartTime')} → "
                  f"{c.get('pauseEndTime')} | annual={c.get('isAnnual')} | by {c.get('updatedBy')} | "
                  f"{'ACTIVE' if live else 'past'}")


if __name__ == "__main__":
    main()
