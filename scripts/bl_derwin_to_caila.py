#!/usr/bin/env python3
"""Blue Lagoon (JJnmzad1jSExS24aAOjq): contacts assigned to Derwin -> Caila (Pedro OK 15/12). Backup of every contact
before the PUT (backup/blue-lagoon/derwin-contacts-<ts>.json); no published workflow triggers on contact change/assign.
  python3 scripts/bl_derwin_to_caila.py [--apply]
"""
from __future__ import annotations

import json
import sys
import time

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import SERVICES, Agency  # noqa: E402

LOC, DERWIN, CAILA = "JJnmzad1jSExS24aAOjq", "Pz3zCk8zZWrOHUC933SL", "GTy9P78UHwBQtLHTC6mV"


def assigned(a: Agency, uid: str) -> list[dict]:
    out, page = [], 1
    while True:
        r = a.call("POST", SERVICES, "/contacts/search", body={
            "locationId": LOC, "page": page, "pageLimit": 100,
            "filters": [{"field": "assigned_to", "operator": "eq", "value": uid}]})
        cs = r.get("contacts", [])
        out += cs
        if len(cs) < 100:
            return out
        page += 1


def main() -> int:
    a = Agency()
    cs = assigned(a, DERWIN)
    print("Derwin:", len(cs), "| Caila:", len(assigned(a, CAILA)))
    if "--apply" not in sys.argv:
        return 0
    bdir = ROOT / "backup" / "blue-lagoon"; bdir.mkdir(parents=True, exist_ok=True)
    (bdir / f"derwin-contacts-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(cs))
    bad = 0
    for c in cs:
        try:
            a.call("PUT", SERVICES, f"/contacts/{c['id']}", body={"assignedTo": CAILA})
        except Exception as e:  # noqa: BLE001
            bad += 1; print("ERR", c["id"], str(e)[:120])
    time.sleep(10)
    print("after: Derwin", len(assigned(a, DERWIN)), "| Caila", len(assigned(a, CAILA)), "| errors", bad)
    return 0


if __name__ == "__main__":
    sys.exit(main())
