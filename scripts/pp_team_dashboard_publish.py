#!/usr/bin/env python3
"""Publish the team board page (site/team-dashboard/index.html + reports/team-dashboard/page.json) to n8n.

The data is inlined into the page (placeholder /*DASH_DATA*/null) and POSTed to the n8n workflow
"Team Dashboard (team board page)" (c7AKOYjXblWMtsrW), which stores it in the data table "Team Dashboard"
and serves it at https://n8n.vortexsystems.tech/webhook/team-dash?k=<viewer key>.

Admin key: env CRM_GUIDE_ADMIN_KEY (the same key as the CRM guide; also in the workflow's "Check admin key"
node). The viewer key lives only in the "Check viewer key" node. Never commit either.

  python3 scripts/pp_team_dashboard_publish.py            # publish
  python3 scripts/pp_team_dashboard_publish.py --out x.html  # only write the page locally
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = "https://n8n.vortexsystems.tech/webhook"


def build(page_json):
    data = json.loads(Path(page_json).read_text())
    s = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    s = s.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    tpl = (ROOT / "site/team-dashboard/index.html").read_text()
    if "/*DASH_DATA*/null" not in tpl:
        sys.exit("placeholder /*DASH_DATA*/null not found in the template")
    return tpl.replace("/*DASH_DATA*/null", s, 1), data.get("generated", "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "reports/team-dashboard/page.json"))
    ap.add_argument("--out", help="write the page here instead of publishing")
    a = ap.parse_args()
    html, generated = build(a.data)
    if a.out:
        Path(a.out).write_text(html)
        print(f"wrote {a.out} ({len(html) // 1024} KB)")
        return
    key = os.environ.get("CRM_GUIDE_ADMIN_KEY", "")
    if not key:
        sys.exit("CRM_GUIDE_ADMIN_KEY not set (value is in the n8n workflow node 'Check admin key')")
    req = urllib.request.Request(f"{HOST}/team-dash-admin", method="POST",
                                 data=json.dumps({"html": html, "generated": generated}).encode(),
                                 headers={"Content-Type": "application/json", "x-admin-key": key})
    with urllib.request.urlopen(req, timeout=120) as r:
        res = json.loads(r.read() or b"{}")
    if not res.get("ok"):
        sys.exit(f"publish refused: {res}")
    print(f"published {len(html) // 1024} KB, data from {generated}")


if __name__ == "__main__":
    main()
