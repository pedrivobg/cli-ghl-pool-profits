#!/usr/bin/env python3
"""Pool Duck East Orlando (Luis): postcard QR landing page — CRM side (Frank 15/12, thread 1a27b1fb231517d5).

    GHL_AGENCY=poolduck python3 scripts/pd_eo_postcard.py plan|apply

1. Form "Postcard - Free Quote" = copy of the newest version of the account's "Landing Page - Optin Form" (same
   fields, A2P consent, Terms/Privacy links), button "GET MY FREE QUOTE", phone with US country picker.
2. The form joins the trigger of the published "Website Form Fill To Pipeline" (card in 01. Pool Leads > New Lead,
   tag new lead, SMS to the team, task) → same path as every other form lead.
3. Tag `postcard` + flow "Postcard - Tag" (trigger: the new form, only adds the tag; no card, no message), so postcard
   leads can be counted apart (Ed decides if the truck QR gets its own tracking).
The page itself (Atif's design) and the domain (eastorlandoflorida.poolduck.com, CNAME → sites.ludicrous.cloud) come
next; the form embeds there. GET + backup in backup/pool-duck-east-orlando/ before every write.
"""
from __future__ import annotations

import copy
import sys
import time

import ps_ads_forms as ps
import wr_leak_lp as base_mod
from _common import ROOT, keep_redirect, load_dotenv

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

LOC = "m2glhRgphyM7uXh4Rc8u"
ps.LOC = LOC
BASE_FORM = "RcPtR4vUTAlG9S0CEm52"   # Landing Page - Optin Form
MAIN_WF = "bc26be39-8521-4f43-baae-b38895e386c3"  # Website Form Fill To Pipeline (published)
NAME = "Postcard - Free Quote"
FLOW = "Postcard - Tag"
TAG = "postcard"
CTA = "GET MY FREE QUOTE"
base_mod.BDIR = ROOT / "backup" / "pool-duck-east-orlando"
backup = base_mod.backup


def build(fd0: dict) -> dict:
    fd = copy.deepcopy(fd0)
    for x in fd["form"]["fields"]:
        if x.get("tag") == "phone":
            x["enableCountryPicker"] = True
        elif x.get("type") == "submit":
            x["label"] = f'<p style="text-align: center;padding-left: 0px!important;"><strong>{CTA}</strong></p>'
    return keep_redirect(fd)


def main() -> int:
    apply = (sys.argv[1] if len(sys.argv) > 1 else "plan") == "apply"
    load_dotenv()
    a = Agency()
    base = a.call("GET", BACKEND, f"/forms/{BASE_FORM}")["form"]
    fd0 = base_mod.latest_fd(base)
    backup(f"form-{BASE_FORM}", {"form": base, "latest": fd0})
    new = build(fd0)
    print("fields:", [(x.get("tag"), x.get("type")) for x in new["form"]["fields"]])
    forms = {f["name"]: f["_id"] for f in a.call("GET", BACKEND, "/forms/", params={"locationId": LOC, "limit": 100})["forms"]}
    fid = forms.get(NAME)
    if not fid and apply:
        res = a.call("POST", BACKEND, "/forms/", body={"name": NAME, "locationId": LOC, "formData": new})
        fid = (res.get("form") or res).get("_id")
        print("   ✓ form criado", fid)
        for wait in (5, 15, 30, 60, 120, 240):
            time.sleep(wait)
            try:
                a.call("POST", BACKEND, f"/forms/{fid}", body={"name": NAME, "formData": new})
                print("   ✓ form regravado")
                break
            except Exception as e:  # noqa: BLE001
                print("   …", str(e)[:80])
    print("form id:", fid)

    if apply and TAG not in {t["name"].lower() for t in a.tags(LOC)}:
        a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": TAG})
        print("   ✓ tag", TAG)

    t = [t for t in a.triggers(LOC, MAIN_WF) if not t.get("deleted") and t.get("type") == "form_submission"][0]
    c = next(c for c in t["conditions"] if c.get("field") == "form.id")
    print("main trigger forms:", c["value"])
    if apply and fid and fid not in c["value"]:
        backup(f"wf-{MAIN_WF}", {"workflow": a.workflow(LOC, MAIN_WF), "triggers": a.triggers(LOC, MAIN_WF)})
        c["value"] = [*c["value"], fid]
        body = {k: t[k] for k in ("type", "name", "masterType", "conditions", "targetActionId") if k in t}
        a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={**body, "schedule_config": {}, "id": t["id"],
               "workflowId": MAIN_WF, "workflow_id": MAIN_WF, "location_id": LOC,
               "actions": [{"workflow_id": MAIN_WF, "type": "add_to_workflow"}]})
        time.sleep(3)
        got = next(x for x in a.triggers(LOC, MAIN_WF) if x["id"] == t["id"])
        print("   ✓ main trigger:", next(c for c in got["conditions"] if c.get("field") == "form.id")["value"], got.get("active"))

    flows = {w["name"]: w["id"] for w in a.workflows(LOC)}
    if FLOW in flows:
        print(FLOW, "já existe", flows[FLOW])
    elif apply and fid:
        main_wf = a.workflow(LOC, MAIN_WF)
        tpl = ps.chain([ps.tags([TAG])])
        wid = ps.create_flow(a, FLOW, main_wf.get("parentId"), tpl, publish=False)
        tb = ps.trigger_body(wid, fid, tpl[0]["id"])
        tr = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=tb)
        a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{tr['id']}", body={**tb, "id": tr["id"]})
        time.sleep(2)
        live = a.workflow(LOC, wid)
        a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": FLOW, "version": live.get("version", 1),
               "status": "published", "parentId": main_wf.get("parentId"), "allowMultiple": True,
               "workflowData": {"templates": live["workflowData"]["templates"]}})
        time.sleep(3)
        print("   ✓", FLOW, wid, a.workflow(LOC, wid).get("status"),
              [(x.get("type"), x.get("active"), x.get("conditions")) for x in a.triggers(LOC, wid) if not x.get("deleted")])
    return 0


if __name__ == "__main__":
    sys.exit(main())
