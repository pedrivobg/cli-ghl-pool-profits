#!/usr/bin/env python3
"""Fleet guard against the SMS loop (Pedro "sim" 28/11; incident Clear Pool 23/11, cp_sms_loop_fix.py).

"Inbound SMS - Notify Owner" texts the owner's cell for every text that reaches the account. If that cell has an
auto-reply (vacation, iPhone "driving", after hours), the auto-reply comes back to the account line → new alert → new
auto-reply... (Clear Pool: 100+ texts). Fix, same as Clear Pool (live since 23/11, loop stopped):
  1. tag `owner - no sms alert` on the contact of every number that receives that alert (contact created with the tag
     when the number isn't a contact yet, so even the first auto-reply is skipped);
  2. "Doesn't Have Tag owner - no sms alert" condition on the workflow's Customer Replied trigger(s).
Leads and customers are unaffected. GET + backup (contacts, triggers) before every write.

    python3 scripts/pp_sms_loop_guard.py plan  --all
    python3 scripts/pp_sms_loop_guard.py apply --only "Southern Pool + Outdoors"
    python3 scripts/pp_sms_loop_guard.py apply --all
    GHL_AGENCY=poolduck python3 scripts/pp_sms_loop_guard.py apply --all
"""
from __future__ import annotations

import argparse
import json
import time

from _common import ROOT, Agency, load_dotenv, select, slugify
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES

NAME = "Inbound SMS - Notify Owner"
TAG = "owner - no sms alert"
COND = {"field": "contact.tags", "id": "doesnot-have-tag", "title": "Doesn't Have Tag", "type": "select",
        "operator": "index-of-false", "value": TAG}


def e164(p: str | None) -> str | None:
    d = "".join(ch for ch in str(p or "") if ch.isdigit())
    if len(d) == 10:
        return "+1" + d
    if len(d) == 11 and d.startswith("1"):
        return "+" + d
    return ("+" + d) if len(d) > 11 else None


def recipients(steps: list[dict], users: list[dict]) -> dict[str, str]:
    """{phone: label} of everyone the workflow's SMS alerts go to."""
    by_id = {u["id"]: u for u in users}
    out: dict[str, str] = {}
    for s in steps:
        at = s.get("attributes") or {}
        if s.get("type") != "internal_notification" or at.get("type") != "sms":
            continue
        sms = at.get("sms") or {}
        ut = sms.get("userType")
        targets = list(sms.get("selectedUser") or []) if ut in ("user", None) else []
        if ut in ("all", "assign"):  # all users / contact owner: any user with a phone may receive it
            targets = [u["id"] for u in users]
        for uid in targets:
            u = by_id.get(uid) or {}
            p = e164(u.get("phone"))
            if p:
                out[p] = u.get("name") or "owner"
        for key in ("smsNumber", "to", "customNumber", "phone"):
            for p in (sms.get(key) if isinstance(sms.get(key), list) else [sms.get(key)]):
                p = e164(p) if isinstance(p, str) and "{{" not in p else None
                if p:
                    out[p] = "custom number"
    return out


def guard(a: Agency, loc: dict, write: bool) -> str:
    lid, n = loc["id"], loc["name"]
    flows = [w for w in a.workflows(lid) if w["name"] == NAME]
    if not flows:
        return "no notify flow"
    users = a.users(lid)
    bdir = ROOT / "backup" / slugify(n)
    st = time.strftime("%Y%m%d-%H%M%S")
    notes = []
    for w in flows:
        wf = a.workflow(lid, w["id"])
        rec = recipients(wf["workflowData"]["templates"], users)
        trs = [t for t in a.triggers(lid, w["id"]) if t.get("type") == "customer_reply" and not t.get("deleted")]
        todo_tr = [t for t in trs if not any(c.get("value") == TAG for c in t.get("conditions") or [])]
        todo_ct = []
        for p, label in rec.items():
            r = a.call("GET", SERVICES, "/contacts/search/duplicate", params={"locationId": lid, "number": p})
            c = r.get("contact") or {}
            if not c or TAG not in (c.get("tags") or []):
                todo_ct.append((p, label, c))
        notes.append(f"{w['status']}: {len(rec)} recipient(s) {sorted(rec)}; contacts to tag {len(todo_ct)}; "
                     f"triggers to filter {len(todo_tr)}/{len(trs)}")
        if not write or not (todo_tr or todo_ct):
            continue
        bdir.mkdir(parents=True, exist_ok=True)
        try:
            a.call("POST", BACKEND, f"/workflow/{lid}/tags/create", body={"tag": TAG})
        except Exception:  # noqa: BLE001 — exists
            pass
        for p, label, c in todo_ct:
            if c:
                (bdir / f"contact-{c['id']}-{st}.json").write_text(json.dumps(c))
                a.call("POST", SERVICES, f"/contacts/{c['id']}/tags", body={"tags": [TAG]})
            else:
                first, _, last = (label if label not in ("owner", "custom number") else "Owner alert phone").partition(" ")
                a.call("POST", SERVICES, "/contacts/", body={"locationId": lid, "firstName": first, "lastName": last or "(owner)",
                                                            "phone": p, "tags": [TAG]})
        if todo_tr:
            (bdir / f"{w['id']}-triggers-{st}.json").write_text(json.dumps(trs))
        for t in todo_tr:
            body = {**t, "conditions": (t.get("conditions") or []) + [COND], "workflowId": w["id"],
                    "workflow_id": w["id"], "location_id": lid}
            a.call("PUT", BACKEND, f"/workflow/{lid}/trigger/{t['id']}", body=body)
        time.sleep(4)
        ok_tr = all(any(c.get("value") == TAG for c in t.get("conditions") or [])
                    for t in a.triggers(lid, w["id"]) if t.get("type") == "customer_reply" and not t.get("deleted"))
        ok_ct = all(TAG in ((a.call("GET", SERVICES, "/contacts/search/duplicate",
                                    params={"locationId": lid, "number": p}).get("contact") or {}).get("tags") or [])
                    for p in rec)
        notes.append(f"   applied → triggers {'ok' if ok_tr else 'DIFF'}, contacts {'ok' if ok_ct else 'DIFF'}, "
                     f"status {a.workflow(lid, w['id'])['status']}")
    return " | ".join(notes)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["plan", "apply"])
    ap.add_argument("--only", action="append")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    for loc in sorted(select(a.locations(), args.only, args.all, False), key=lambda x: x["name"]):
        try:
            print(f"== {loc['name']}: {guard(a, loc, args.mode == 'apply')}")
        except Exception as e:  # noqa: BLE001
            print(f"== {loc['name']}: ERROR {str(e)[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
