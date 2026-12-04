#!/usr/bin/env python3
"""Pool Duck Lakewood Ranch: returning customers should not get a New Lead card when they call (Val, 04/12).

The call flows that create a card in "01. Pool Leads" skip a contact only by tags (spam / dnd / existing customer).
Customers that the QuickBooks sync creates or updates arrive with source "quickbooks" and often no tag yet
(Jeffery and Jan Andrews, Ari Ariel...), so their next call made a New Lead card. This adds
`contact source != quickbooks` to the "Lead" branch of the first if/else ("Not spam / not a customer?") in every
published workflow that has that check and a create_opportunity step. Tested on a ZZ copy (04/12): source
quickbooks -> else branch, empty source / Google Ads -> Lead branch.

    GHL_AGENCY=poolduck python3 scripts/pd_lwr_returning.py          # plan
    GHL_AGENCY=poolduck python3 scripts/pd_lwr_returning.py --apply
"""
from __future__ import annotations

import argparse
import json
import time

from _common import ROOT, load_dotenv

load_dotenv()

import ps_ads_forms as ps  # noqa: E402

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency  # noqa: E402

LOC = "MosKIX4oux96vchwHZ5W"
ps.LOC = LOC


def has_qb(conds: list[dict]) -> bool:
    return any(c.get("conditionSubType") == "source" and c.get("conditionValue") == "quickbooks" for c in conds)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    a = Agency()
    for w in a.workflows(LOC):
        if w.get("status") != "published":
            continue
        d = a.workflow(LOC, w["id"])
        tpl = d["workflowData"]["templates"]
        if not any(s.get("type") == "create_opportunity" for s in tpl):
            continue
        head = next((s for s in tpl if s.get("type") == "if_else" and s.get("attributes", {}).get("branches")), None)
        if not head or "existing customer" not in json.dumps(head["attributes"]):
            continue
        seg = head["attributes"]["branches"][0]["segments"][0]
        if has_qb(seg["conditions"]):
            print(f"= {w['name']}: already skips quickbooks")
            continue
        print(f"+ {w['name']} ({w['id'][:8]}): branch '{head['attributes']['branches'][0]['name']}' "
              f"[{seg.get('operator')}] + source != quickbooks")
        if not args.apply:
            continue
        bdir = ROOT / "backup" / "poolduck-lakewood-ranch"
        bdir.mkdir(parents=True, exist_ok=True)
        (bdir / f"wf-{w['id']}-before-returning-{time.strftime('%Y%m%d-%H%M')}.json").write_text(json.dumps(d, indent=1))
        assert seg.get("operator") == "and"
        seg["conditions"].append(ps.cond("source", "!=", "quickbooks"))
        a.call("PUT", BACKEND, f"/workflow/{LOC}/{w['id']}", body={
            "name": d["name"], "version": d.get("version", 1), "status": "published", "parentId": d.get("parentId"),
            "workflowData": {"templates": tpl}})
        time.sleep(4)
        got = a.workflow(LOC, w["id"])
        h2 = next(s for s in got["workflowData"]["templates"] if s["id"] == head["id"])
        ok = has_qb(h2["attributes"]["branches"][0]["segments"][0]["conditions"]) and got.get("status") == "published"
        print(f"   {'✓' if ok else '✗'} readback (status {got.get('status')}, allowMultiple {got.get('allowMultiple')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
