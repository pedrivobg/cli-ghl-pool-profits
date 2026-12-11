#!/usr/bin/env python3
"""Wrigley's: Leak Detection landing page (ClickUp 86bc6vqr6, Val, 11/12) → GHL form + same lead path as Repairs.

    python3 scripts/wr_leak_lp.py plan
    python3 scripts/wr_leak_lp.py apply

The Repairs / Weekly / Green-to-clean LPs all embed ONE form, "FORM - GOOGLE ADS" (FzFeaYv1h8UIiZzz6bOj), and its only
workflow is "Adwords Form Fill To Pipeline" (card Pool Leads → New Lead, source "Adwords Form Fill", tags adwords/form/
new lead/adwords form fill, e-mail + SMS to Shane, task after 1 h). No service is recorded there and no text goes to
the lead. Source/gclid/UTM come from GHL's own attribution (submission eventData / contact attributionSource).
1. Form "Leak Detection LP" = copy of the newest version of FORM - GOOGLE ADS (same fields/style/thank-you page);
   ZIP required (brief: name, phone, ZIP required; e-mail optional), phone placeholder fixed, button = brief CTA.
2. The new form joins the trigger of "Adwords Form Fill To Pipeline" (same card/alerts/task → one card per submit).
3. "Service Needed" gets the option "Leak Detection"; tag "leak detection"; new flow "Leak Detection LP - Service"
   (trigger: the new form) sets Service Needed = Leak Detection + tag. It creates no card and sends nothing.
GET + backup in backup/wrigleys-pool-co/ before every write.
"""
from __future__ import annotations

import copy
import json
import sys
import time

import requests

from _common import ROOT, keep_redirect, load_dotenv
import ps_ads_forms as ps

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC = "NwHaw9wVRRVZtSLAqcfe"
ps.LOC = LOC
BASE_FORM = "FzFeaYv1h8UIiZzz6bOj"
MAIN_WF = "bddb04d0-8f40-4bd2-b7d0-f98d175f0ee1"  # Adwords Form Fill To Pipeline
SERVICE_FIELD = "RLJ9du9IxSW0EYG5c7WX"           # Service Needed (SINGLE_OPTIONS)
SERVICE = "Leak Detection"
TAG = "leak detection"
NAME = "Leak Detection LP"
FLOW = "Leak Detection LP - Service"
CTA = "REQUEST A LEAK DETECTION QUOTE"
BDIR = ROOT / "backup" / "wrigleys-pool-co"


def backup(name: str, data) -> None:
    BDIR.mkdir(parents=True, exist_ok=True)
    (BDIR / f"{name}-{int(time.time())}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))


def latest_fd(form: dict) -> dict:
    vh = sorted(form.get("versionHistory") or [], key=lambda v: v.get("updatedAt") or "")
    return requests.get(vh[-1]["formDataDownloadUrl"], timeout=60).json() if vh else form["formData"]


def build(base_fd: dict) -> dict:
    fd = copy.deepcopy(base_fd)
    f = fd["form"]
    for x in f["fields"]:
        if x["tag"] == "postal_code":
            x["required"] = True
        elif x["tag"] == "email":
            x["required"] = False
        elif x["tag"] == "phone":
            x["placeholder"] = "Phone"
        elif x["tag"] == "button":
            x["label"] = f"<p>{CTA}</p>"
    for c in (f.get("address") or {}).get("children") or []:
        if c.get("tag") == "postal_code":
            c["required"] = True
    return keep_redirect(fd)


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "plan"
    load_dotenv()
    a = Agency()
    apply = mode == "apply"
    base = a.call("GET", BACKEND, f"/forms/{BASE_FORM}")["form"]
    base_fd = latest_fd(base)
    backup(f"form-{BASE_FORM}", {"form": base, "latest": base_fd})
    forms = {f["name"]: f["_id"] for f in a.call("GET", BACKEND, "/forms/", params={"locationId": LOC, "limit": 100})["forms"]}
    new = build(base_fd)
    print("form fields:", [(x["tag"], x.get("required")) for x in new["form"]["fields"]],
          "action:", new["form"]["formAction"].get("redirect_url"))

    # 1. form
    fid = forms.get(NAME)
    if not fid and apply:
        res = a.call("POST", BACKEND, "/forms/", body={"name": NAME, "locationId": LOC, "formData": new})
        fid = (res.get("form") or res).get("_id")
        print("   ✓ form criado", fid)
    if fid and apply:
        for wait in (5, 15, 30, 60, 120, 240):  # new form: 404 on POST for a few minutes; create drops redirect_url
            time.sleep(wait)
            try:
                a.call("POST", BACKEND, f"/forms/{fid}", body={"name": NAME, "formData": new})
                print("   ✓ form regravado (redirect_url)")
                break
            except Exception as e:  # noqa: BLE001
                print("   …", str(e)[:80])
    print("form id:", fid)

    # 2. field option + tag
    cf = a.call("GET", SERVICES, f"/locations/{LOC}/customFields/{SERVICE_FIELD}")["customField"]
    opts = list(cf.get("picklistOptions") or [])
    print("Service Needed:", opts)
    if SERVICE not in opts and apply:
        backup(f"field-{SERVICE_FIELD}", cf)
        a.call("PUT", SERVICES, f"/locations/{LOC}/customFields/{SERVICE_FIELD}",
               body={"name": cf["name"], "dataType": cf["dataType"], "placeholder": cf.get("placeholder", ""),
                     "position": cf.get("position", 0), "options": [*opts, SERVICE]})
        time.sleep(3)
        print("   ✓", a.call("GET", SERVICES, f"/locations/{LOC}/customFields/{SERVICE_FIELD}")["customField"]["picklistOptions"])
    if apply and TAG not in {t["name"].lower() for t in a.tags(LOC)}:
        a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": TAG})
        print("   ✓ tag", TAG)

    # 3. main trigger
    trs = [t for t in a.triggers(LOC, MAIN_WF) if not t.get("deleted") and t.get("type") == "form_submission"]
    t = trs[0]
    c = next(c for c in t["conditions"] if c.get("field") == "form.id")
    print("main trigger forms:", c["value"])
    if apply and fid and fid not in c["value"]:
        backup(f"wf-{MAIN_WF}", {"workflow": a.workflow(LOC, MAIN_WF), "triggers": a.triggers(LOC, MAIN_WF)})
        want = [*c["value"], fid]
        c["value"] = want
        body = {k: t[k] for k in ("type", "name", "masterType", "conditions", "targetActionId") if k in t}
        a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={**body, "schedule_config": {}, "id": t["id"],
               "workflowId": MAIN_WF, "workflow_id": MAIN_WF, "location_id": LOC,
               "actions": [{"workflow_id": MAIN_WF, "type": "add_to_workflow"}]})
        time.sleep(3)
        got = next(x for x in a.triggers(LOC, MAIN_WF) if x["id"] == t["id"])
        print("   ✓ main trigger:", next(c for c in got["conditions"] if c.get("field") == "form.id")["value"], got.get("active"))

    # 4. service flow
    flows = {w["name"]: w["id"] for w in a.workflows(LOC)}
    if FLOW in flows:
        print(FLOW, "já existe", flows[FLOW])
    elif apply and fid:
        main = a.workflow(LOC, MAIN_WF)
        tpl = ps.chain([
            ("update_contact_field", "Set Service Needed = Leak Detection", {
                "type": "update_contact_field", "actionType": "update_field_data",
                "fields": [{"field": SERVICE_FIELD, "value": SERVICE, "title": cf["name"], "type": "select", "date": ""}]}),
            ps.tags([TAG]),
        ])
        wid = ps.create_flow(a, FLOW, main.get("parentId"), tpl, publish=False)
        tb = ps.trigger_body(wid, fid, tpl[0]["id"])
        tr = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=tb)
        a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{tr['id']}", body={**tb, "id": tr["id"]})
        time.sleep(2)
        live = a.workflow(LOC, wid)
        a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": FLOW, "version": live.get("version", 1),
               "status": "published", "parentId": main.get("parentId"), "allowMultiple": True,
               "workflowData": {"templates": live["workflowData"]["templates"]}})
        time.sleep(3)
        live = a.workflow(LOC, wid)
        print("   ✓", FLOW, wid, live.get("status"),
              [(x.get("type"), x.get("active"), x.get("conditions")) for x in a.triggers(LOC, wid) if not x.get("deleted")])
    return 0


if __name__ == "__main__":
    sys.exit(main())
