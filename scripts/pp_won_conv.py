#!/usr/bin/env python3
""""Won -> Google Ads": pick the conversion action and turn re-entry off (Val 30/11: no duplicate conversions).

    python3 scripts/pp_won_conv.py <locationId> [--conversion "<name>"] [--apply]

GET + backup (backup/<slug>/<wid>-<stamp>.json), then PUT with the google_adword step pointing at the conversion (name +
conversion_action_id from GET /ad-publishing/google/conversions) and allowMultiple = false, so a contact moved across
Won stages (or back to Won) uploads once. Status stays as it is.
"""
from __future__ import annotations

import argparse
import json
import sys
import time

from _common import ROOT, load_dotenv
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency, slugify

FLOW = "Won -> Google Ads"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("loc")
    ap.add_argument("--conversion")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    loc = a.location(args.loc)
    loc = loc.get("location", loc)
    wid = next(w["id"] for w in a.workflows(args.loc) if w["name"] == FLOW)
    live = a.workflow(args.loc, wid)
    tpl = live["workflowData"]["templates"]
    steps = [s for s in tpl if s["type"] == "google_adword"]
    print(f"{loc['name']} · {FLOW} {live['status']} · allowMultiple={live.get('allowMultiple')} · "
          f"{[s['attributes'].get('conversion_name') for s in steps]}")
    if args.conversion:
        convs = {c["conversion_name"]: c for c in a.get(SERVICES, "/ad-publishing/google/conversions",
                                                         {"locationId": args.loc})}
        c = convs.get(args.conversion) or sys.exit(f"conversão não listada: {sorted(convs)}")
        for s in steps:
            s["attributes"].update(conversion_name=c["conversion_name"], conversion_type=c["conversion_name"],
                                   conversion_action_id=c["conversion_action_id"])
            s["name"] = f"Google Ads: {c['conversion_name']}"
    if not args.apply:
        print("plan:", json.dumps([s["attributes"] for s in steps]), "allowMultiple -> False")
        return 0
    bdir = ROOT / "backup" / slugify(loc["name"])
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / f"{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(a.workflow(args.loc, wid), indent=1))
    a.call("PUT", BACKEND, f"/workflow/{args.loc}/{wid}", body={
        "name": live["name"], "version": live.get("version", 1), "status": live["status"], "parentId": live.get("parentId"),
        "allowMultiple": False, "workflowData": {"templates": tpl}})
    time.sleep(4)
    got = a.workflow(args.loc, wid)
    trs = [t for t in a.triggers(args.loc, wid) if not t.get("deleted")]
    print(f"   depois: {got['status']} · allowMultiple={got.get('allowMultiple')} · "
          f"{[s['attributes'].get('conversion_name') + '/' + str(s['attributes'].get('conversion_action_id')) for s in got['workflowData']['templates'] if s['type'] == 'google_adword']}"
          f" · gatilhos ativos {sum(bool(t.get('active')) for t in trs)}/{len(trs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
