#!/usr/bin/env python3
"""Capital Lawn & Pool: the 2 forms of the new site (capitallawnpool.kinsta.cloud) → card + alerts (Frank, ClickUp chat
"Capital Lawn & Pool" msg 80140077144680, 28/12: get everything ready on our end before the site goes live).

Found live 29/12: "CLP Website - Homepage Quote Form" (CVLHhZAk0Tj0tGYEIaEZ, home) and "CLP Website - Service Page Quote
Form" (jDqqfx8kgmtad7vgiBuO, /contact and service pages) were in NO workflow trigger (no card, no alert). Field "Service
needed" is the account's own, consent names the business with STOP/HELP, thank-you message on the form: all fine.
Fix: both forms join the trigger of the published "Website Form Fill To Pipeline"; phone gets the US country picker.

    python3 scripts/cap_site_forms.py [--apply]
"""
from __future__ import annotations

import argparse
import json
import time

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, Agency  # noqa: E402
from wp_site_forms import latest_form  # noqa: E402
from pp_lead_email import email_step, insert_after, put  # noqa: E402

LOC = "0FSiPPwFKaeanOv7FUIg"
FORMS = ["CVLHhZAk0Tj0tGYEIaEZ", "jDqqfx8kgmtad7vgiBuO"]
FLOW_NAME = "Website Form Fill To Pipeline"
BDIR = ROOT / "backup" / "capital-lawn-pool-llc"
# 29/12 (site live on capitallawnandpool.com): e-mail alert to Zuriel after the SMS, same as WP Pools/Bonneville/Smart Chem
TO = ["capitallandp@gmail.com"]  # Business Email custom value = Zuriel's user e-mail
SUBJECT = "🚨 New website lead: {{contact.name}}"
HEAD = "🚨 NEW LEAD FROM YOUR WEBSITE 🚨"
LINES = ["Name: {{contact.name}}", "Phone: {{contact.phone}}", "Email: {{contact.email}}",
         "The card is in Opportunities → Pool Leads → New Lead."]


def email(a: Agency, flow: str, apply: bool) -> None:
    live = a.workflow(LOC, flow)
    tpl = live["workflowData"]["templates"]
    if any(s["type"] == "internal_notification" and s["attributes"].get("type") == "email" for s in tpl):
        print("flow: e-mail já existe"); return
    after = next(s for s in tpl if s["type"] == "internal_notification" and s["attributes"].get("type") == "sms")["id"]
    for to in TO:
        st = email_step(SUBJECT, HEAD, LINES, to)
        tpl = insert_after(tpl, after, st)
        after = st["id"]
    print("flow:", [s["name"] for s in sorted(tpl, key=lambda s: s.get("order", 0))])
    if not apply:
        return
    put(a, LOC, flow, live, tpl)
    time.sleep(5)
    chk = a.workflow(LOC, flow)
    t2 = chk["workflowData"]["templates"]
    ok = len(t2) == len(tpl) and chk["status"] == live["status"] and chk.get("allowMultiple") == live.get("allowMultiple")
    print(("✓" if ok else "✗ VERIFICAR"), chk["status"], [s["name"] for s in sorted(t2, key=lambda s: s.get("order", 0))])


def flow_id(a: Agency) -> str:
    return next(w["id"] for w in a.workflows(LOC) if w.get("name") == FLOW_NAME)


def trigger(a: Agency, flow: str, apply: bool) -> None:
    t = next(t for t in a.triggers(LOC, flow) if not t.get("deleted") and t.get("type") == "form_submission")
    c = next(c for c in t["conditions"] if c.get("field") == "form.id")
    miss = [f for f in FORMS if f not in c["value"]]
    print("trigger forms:", c["value"], "+", miss)
    if not (apply and miss):
        return
    c["value"] = [*c["value"], *miss]
    body = {k: t[k] for k in ("type", "name", "masterType", "conditions", "targetActionId") if k in t}
    a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={
        **body, "schedule_config": {}, "id": t["id"], "workflowId": flow, "workflow_id": flow, "location_id": LOC,
        "actions": [{"workflow_id": flow, "type": "add_to_workflow"}]})
    time.sleep(3)
    got = next(x for x in a.triggers(LOC, flow) if x["id"] == t["id"])
    v = next(c for c in got["conditions"] if c.get("field") == "form.id")["value"]
    print(("✓" if all(f in v for f in FORMS) else "✗ VERIFICAR"), "trigger", v, got.get("active"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    a = Agency()
    flow = flow_id(a)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    BDIR.mkdir(parents=True, exist_ok=True)
    if args.apply:
        (BDIR / f"workflow-{flow}-{stamp}.json").write_text(
            json.dumps({"workflow": a.workflow(LOC, flow), "triggers": a.triggers(LOC, flow)}))
    for fid in FORMS:
        fm, fd = latest_form(a, fid)
        ph = next(x for x in fd["form"]["fields"] if x.get("tag") == "phone")
        print("form", fm["name"], "picker ok" if ph.get("enableCountryPicker") else "picker → on")
        if args.apply and not ph.get("enableCountryPicker"):
            (BDIR / f"form-{fid}-{stamp}.json").write_text(json.dumps(fm))
            ph["enableCountryPicker"] = True
            a.call("POST", BACKEND, f"/forms/{fid}", body={"name": fm["name"], "formData": fd})
            time.sleep(8)
            _, chk = latest_form(a, fid)
            p2 = next(x for x in chk["form"]["fields"] if x.get("tag") == "phone")
            print(("✓" if p2.get("enableCountryPicker") and len(chk["form"]["fields"]) == len(fd["form"]["fields"])
                   and str(chk["form"]["formAction"].get("actionType")) == "2" else "✗ VERIFICAR"), "form salvo")
    trigger(a, flow, args.apply)
    email(a, flow, args.apply)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
