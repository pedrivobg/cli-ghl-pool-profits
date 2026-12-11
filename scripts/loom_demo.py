#!/usr/bin/env python3
"""Demo leads for the CRM Loom (docs/loom-crm-script.md), Test Snapshot only.

  python3 scripts/loom_demo.py seed      # 1 demo lead per Pool Leads stage + notes/tasks on 2 cards
  python3 scripts/loom_demo.py cleanup   # delete every contact tagged "zz demo loom" (and its cards)

Safety: Test Snapshot's only user is Pedro; phones are fictional 555-01xx numbers and e-mails @example.com,
so any message a stage workflow sends fails instead of reaching a person. Ids saved in backup/test-snapshot/loom-demo.json.
"""
from __future__ import annotations

import json
import sys
import time

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import SERVICES, Agency  # noqa: E402

LOC = "hmzX5j1dPhOQKX2dH4kf"  # Test Snapshot
TAG = "zz demo loom"
OUT = ROOT / "backup" / "test-snapshot" / "loom-demo.json"
LEADS = [  # stage name prefix -> (first, last, source, value)
    ("New Lead", "Sarah", "Mitchell", "inbound call", 0),
    ("No Response", "Brian", "Cole", "website form", 0),
    ("In Communication", "Maria", "Lopez", "Google Ads form", 0),
    ("Scheduled", "Kevin", "Hart", "Google Business Profile call", 0),
    ("Quote Sent", "Linda", "Parker", "website form", 1200),
    ("No Show", "James", "Turner", "Facebook Ads form", 0),
    ("Won - Weekly", "Emily", "Ross", "website form", 180),
    ("Won - One Time", "Daniel", "Reed", "inbound call", 650),
    ("Won - Pool Construction", "Olivia", "Grant", "referral", 45000),
    ("Recurring Customer", "Michael", "Shaw", "website form", 180),
    ("Lost", "Rachel", "Young", "Google Ads call", 0),
]


def stage_id(stages: list[dict], prefix: str) -> str:
    for s in stages:
        if prefix.lower() in s["name"].lower():
            return s["id"]
    raise SystemExit(f"stage not found: {prefix}")


def seed(a: Agency) -> None:
    pipe = next(p for p in a.pipelines(LOC) if p["name"] == "Pool Leads")
    made = []
    for i, (stage, first, last, source, value) in enumerate(LEADS):
        c = a.call("POST", SERVICES, "/contacts/", body={
            "locationId": LOC, "firstName": first, "lastName": last, "email": f"{first.lower()}.{last.lower()}@example.com",
            "phone": f"+1480555{i + 100:04d}"[:12], "tags": [TAG], "source": source})
        cid = (c.get("contact") or c)["id"]
        o = a.call("POST", SERVICES, "/opportunities/", body={
            "locationId": LOC, "pipelineId": pipe["id"], "pipelineStageId": stage_id(pipe["stages"], stage),
            "contactId": cid, "name": f"{first} {last} – {source}", "status": "won" if "Won" in stage else
            ("lost" if stage == "Lost" else "open"), "monetaryValue": value})
        made.append({"contact": cid, "opportunity": (o.get("opportunity") or o)["id"], "stage": stage})
        print("ok", stage, first, last)
        time.sleep(0.3)
    for m, note, task in ((made[2], "Called back, wants weekly service from January. Has a salt pool, 20k gal.",
                           "Send weekly service quote"),
                          (made[4], "Quote sent for filter + pump replacement ($1,200). Follow up Friday.",
                           "Follow up on repair quote")):
        a.call("POST", SERVICES, f"/contacts/{m['contact']}/notes", body={"body": note})
        due = time.strftime("%Y-%m-%dT15:00:00Z", time.gmtime(time.time() + 2 * 86400))
        a.call("POST", SERVICES, f"/contacts/{m['contact']}/tasks",
               body={"title": task, "dueDate": due, "completed": False})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(made, indent=1))
    print(len(made), "demo leads ->", OUT)


def cleanup(a: Agency) -> None:
    made = json.loads(OUT.read_text()) if OUT.exists() else []
    for m in made:
        try:
            a.call("DELETE", SERVICES, f"/contacts/{m['contact']}")
            print("deleted", m["stage"])
        except Exception as e:  # noqa: BLE001
            print("ERR", m["contact"], e)
    OUT.unlink(missing_ok=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    {"seed": seed, "cleanup": cleanup}.get(cmd, lambda _a: sys.exit(__doc__))(Agency())
