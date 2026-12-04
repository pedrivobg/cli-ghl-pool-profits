"""Pool Duck LWR: postcard line (941) 841-7860 also feeds the call -> pipeline workflows.

Missed/Answered Incoming Call To Pipeline only listened to the main line (+19415882227), so a call to the
postcard number got the "postcard" tag but no card (Pedro's test call 4/12). Adds the number to the
`inbound_number` condition of their call_status triggers. GET + backup before each PUT; re-reads after.
Usage: GHL_AGENCY=poolduck python3 scripts/pd_lwr_postcard_pipeline.py [apply]
"""
from __future__ import annotations

import json
import sys
import time

from _common import ROOT, load_dotenv

load_dotenv()

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency  # noqa: E402
from pd_lwr_ads_ivr import DROP  # noqa: E402

LOC = "MosKIX4oux96vchwHZ5W"
NUMBER = "+19418417860"
WFS = ["Missed Incoming Call To Pipeline", "Answered Incoming Call To Pipeline"]
BDIR = ROOT / "backup" / "poolduck-lakewood-ranch"


def main() -> int:
    apply = sys.argv[1:2] == ["apply"]
    a = Agency()
    if a.location(LOC)["name"] != "Pool Duck Lakewood Ranch":
        sys.exit("sub-conta errada")
    wfs = {w["name"]: w["id"] for w in a.workflows(LOC) if w.get("status") == "published"}
    for name in WFS:
        wid = wfs[name]
        for t in [x for x in a.triggers(LOC, wid) if not x.get("deleted")]:
            cond = next((c for c in t["conditions"] if c.get("field") == "inbound_number"), None)
            print(f"{name} / {t.get('name')}: {cond and cond['value']}")
            if not cond or NUMBER in cond["value"] or not apply:
                continue
            BDIR.mkdir(parents=True, exist_ok=True)
            (BDIR / f"trigger-{t['id']}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(t))
            cond["value"] = [*cond["value"], NUMBER]
            body = {k: v for k, v in t.items() if k not in DROP}
            body.update({"workflowId": wid, "workflow_id": wid, "location_id": LOC})
            a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body=body)
    if apply:
        time.sleep(15)
        for name in WFS:
            for t in a.triggers(LOC, wfs[name]):
                print(f"reread {name}: active={t.get('active')} "
                      f"{[c['value'] for c in t['conditions'] if c.get('field') == 'inbound_number']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
