#!/usr/bin/env python3
"""Read-only snapshot of a sub-account's Google Ads lead setup (Val's "review the entire GHL setup" checklist, 30/11).

    python3 scripts/pp_ads_audit.py <locationId> [--json out.json]

Prints: Google Ads link (googleAdwordsId) + conversion actions, phone numbers and what each one rings, every workflow
whose name or triggers touch ads / forms / lead form / sms / calls / won (status, trigger types + filters, steps of
type google_adword / internal_notification / tags / opportunity), and the forms with their redirect. Nothing is written.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

from _common import load_dotenv
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

KEY = re.compile(r"ads|adword|google|form|lead|sms|call|won|ppc|landing|LP", re.I)


def walk(actions):
    for s in actions or []:
        yield s
        for k in ("branches", "children"):
            for b in s.get(k) or []:
                yield from walk(b.get("actions") if isinstance(b, dict) else [])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("loc")
    ap.add_argument("--json")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    loc = args.loc
    L = a.location(loc)
    L = L.get("location", L)
    out = {"name": L.get("name"), "timezone": L.get("timezone"), "googleAdwordsId": L.get("googleAdwordsId")}
    print(f"# {out['name']} tz={out['timezone']} googleAdwordsId={out['googleAdwordsId']!r}")
    try:
        conv = a.get(SERVICES, "/ad-publishing/google/conversions", {"locationId": loc})
    except Exception as exc:  # noqa: BLE001
        conv = f"ERR {exc}"
    out["conversions"] = conv
    print("## conversions", json.dumps(conv)[:1500])
    try:
        nums = a.call("GET", SERVICES, f"/phone-system/numbers/location/{loc}").get("numbers", [])
    except Exception as exc:  # noqa: BLE001
        nums = []
        print("numbers ERR", exc)
    out["numbers"] = nums
    print("## numbers")
    for n in nums:
        print(" ", n.get("phoneNumber"), "|", n.get("friendlyName") or n.get("name"), "| fwd", n.get("forwardingNumber"),
              "| svc", json.dumps(n.get("inboundCallService") or {})[:160])
    users = {u.get("id"): u.get("name") or f"{u.get('firstName')} {u.get('lastName')}" for u in a.users(loc)}
    out["users"] = users
    print("## users", users)
    print("## workflows")
    out["workflows"] = []
    for w in a.workflows(loc):
        wid = w.get("id") or w.get("_id")
        try:
            trg = a.triggers(loc, wid)
        except Exception:  # noqa: BLE001
            trg = []
        ttypes = [t.get("type") for t in trg]
        if not (KEY.search(w.get("name", "")) or any(t in ("google_lead_form_submitted", "form_submission",
                                                          "customer_reply", "call_status", "ivr_incoming_call",
                                                          "pipeline_stage_updated", "inbound_webhook") for t in ttypes)):
            continue
        try:
            full = a.workflow(loc, wid)
        except Exception:  # noqa: BLE001
            full = {}
        steps = list(walk((full.get("workflowData") or {}).get("templates") or full.get("templates") or []))
        rec = {"id": wid, "name": w.get("name"), "status": full.get("status") or w.get("status"),
               "triggers": [{"type": t.get("type"), "name": t.get("name"), "active": t.get("active"),
                             "conditions": t.get("conditions")} for t in trg],
               "steps": [{"type": s.get("type"), "name": s.get("name"), "attributes": s.get("attributes")}
                         for s in steps]}
        out["workflows"].append(rec)
        print(f"- [{rec['status']}] {rec['name']} ({wid})")
        for t in rec["triggers"]:
            print(f"    T {t['type']} active={t['active']} {t['name']!r} {json.dumps(t['conditions'])[:300]}")
        for s in rec["steps"]:
            at = s["attributes"] or {}
            if s["type"] in ("google_adword", "internal_notification", "add_contact_tag", "create_opportunity",
                             "sms", "email", "if_else", "remove_contact_tag", "update_contact_field"):
                extra = ""
                if s["type"] == "google_adword":
                    extra = f"conv={at.get('conversion_name')}/{at.get('conversion_action_id')}"
                elif s["type"] == "add_contact_tag":
                    extra = str(at.get("tags"))
                elif s["type"] == "internal_notification":
                    extra = json.dumps({k: at.get(k) for k in ("type", "userType", "selectedUser", "to", "phone")})[:160]
                elif s["type"] == "create_opportunity":
                    extra = json.dumps({k: at.get(k) for k in ("pipeline_id", "pipeline_stage_id", "source")})[:200]
                print(f"      {s['type']}: {s['name']} {extra}")
    print("## forms")
    out["forms"] = []
    for f in a.forms(loc):
        print(" ", f.get("id") or f.get("_id"), f.get("name"))
        out["forms"].append({"id": f.get("id") or f.get("_id"), "name": f.get("name")})
    if args.json:
        with open(args.json, "w") as fh:
            json.dump(out, fh, indent=1, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
