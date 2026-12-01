#!/usr/bin/env python3
"""Pool Time: delete the Florida cards (Sunwave's leads sent by the old Sunwave Zap, 22/09–30/11) still in New Lead.
Only opportunities (cards); contacts untouched. Backup of every card in backup/pool-time/fl-opps-*.json first.
Zaps turned off by Chris 1/12 01:33 UTC; site on the CRM form.

    python3 scripts/pt_fl_cleanup.py            # list
    python3 scripts/pt_fl_cleanup.py --apply    # backup + DELETE
"""
from __future__ import annotations

import json
import sys
import time

from _common import ROOT, load_dotenv
from cli_anything.gohighlevel.utils.agency import SERVICES, Agency

LOC, NEW = "Ue1ELGKBmfCpt5dyLGoy", "7bb24869-e2bb-4e81-8e30-82c4caa3b892"


def main() -> int:
    load_dotenv()
    a = Agency()
    ops, page = [], 1
    while True:
        r = a.call("GET", SERVICES, "/opportunities/search", params={"location_id": LOC, "limit": 100, "page": page})
        got = r.get("opportunities", [])
        ops += got
        if len(got) < 100:
            break
        page += 1
    sel = []
    for o in ops:
        if o.get("createdAt", "") < "2026-09-20" or o.get("pipelineStageId") != NEW:
            continue
        c = a.call("GET", SERVICES, f"/contacts/{o['contactId']}").get("contact", {})
        st, z = (c.get("state") or "").upper(), c.get("postalCode") or ""
        if (st in ("FL", "FLORIDA") or z[:2] in ("32", "33", "34")) and c.get("source") == "Website Form Fill":
            sel.append({"opp": o["id"], "name": o.get("name"), "zip": z, "created": o.get("createdAt")})
    for s in sel:
        print(s)
    print(len(sel), "cards")
    if "--apply" not in sys.argv:
        return 0
    b = ROOT / "backup" / "pool-time"
    b.mkdir(parents=True, exist_ok=True)
    full = [a.call("GET", SERVICES, f"/opportunities/{s['opp']}") for s in sel]
    (b / f"fl-opps-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps({"selected": sel, "opps": full}, indent=1))
    for s in sel:
        a.call("DELETE", SERVICES, f"/opportunities/{s['opp']}")
        print("apagado", s["name"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
