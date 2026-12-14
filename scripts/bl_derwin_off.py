#!/usr/bin/env python3
"""Blue Lagoon: Derwin out of every Pool Profits alert (Caila, Basecamp 10598566429, 14/12: "Derwin is still getting pool
profits calls. Can we make sure his number is removed entirely?"). Lines already forward to Caila (11/12); this removes
his user from published internal_notification steps (backup first). Contacts assigned to him are only reported.

    python3 scripts/bl_derwin_off.py          # plan
    python3 scripts/bl_derwin_off.py --apply
"""
from __future__ import annotations

import argparse
import json
import time

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency  # noqa: E402

LOC = "JJnmzad1jSExS24aAOjq"
DERWIN = "Pz3zCk8zZWrOHUC933SL"
BDIR = ROOT / "backup" / "blue-lagoon-pool-management"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    a = Agency()
    for w in a.workflows(LOC):
        for i in range(4):
            try:
                d = a.workflow(LOC, w["id"])
                break
            except Exception:  # noqa: BLE001 — transient 503
                time.sleep(3 * (i + 1))
        if d.get("status") != "published":
            continue
        tpl = (d.get("workflowData") or {}).get("templates") or []
        hits = []
        for s in tpl:
            at = s.get("attributes") or {}
            sub = at.get(at.get("type") or "") if s.get("type") == "internal_notification" else None
            if isinstance(sub, dict) and DERWIN in (sub.get("selectedUser") or []):
                hits.append(s)
        if not hits:
            continue
        print(f"   {d['name']}: {[s['name'] for s in hits]}")
        if not args.apply:
            continue
        BDIR.mkdir(parents=True, exist_ok=True)
        (BDIR / f"workflow-{w['id']}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(d, ensure_ascii=False))
        for s in hits:
            sub = s["attributes"][s["attributes"]["type"]]
            sub["selectedUser"] = [u for u in sub["selectedUser"] if u != DERWIN]
        a.call("PUT", BACKEND, f"/workflow/{LOC}/{w['id']}", body={
            "name": d["name"], "version": d.get("version", 1), "status": d["status"], "parentId": d.get("parentId"),
            "workflowData": {"templates": tpl}})
        time.sleep(3)
        got = a.workflow(LOC, w["id"])
        left = [s for s in got["workflowData"]["templates"] if DERWIN in json.dumps(s.get("attributes"))]
        print(f"   {'✓' if not left and got['status'] == 'published' else '✗ VERIFICAR'} {d['name']} ({got['status']})")
    r = a.call("POST", SERVICES, "/contacts/search", body={"locationId": LOC, "pageLimit": 1, "filters": [
        {"field": "assigned_to", "operator": "eq", "value": DERWIN}]})
    print(f"   contatos atribuídos ao Derwin: {r.get('total')} (não mexo sem OK)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
