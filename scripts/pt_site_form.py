#!/usr/bin/env python3
"""Pool Time: "Main Website Form" in the CRM to replace the WPForms "Get Your Free Estimate" (#198, every page of
pooltimeriverside.com). Frank 30/11. Same fields as the site form (Name, Service Needed, Phone, Zip Code, Email,
Are You A New Customer?) + the account's SMS consent; design = Bonneville Main Website Form (approved 13/11) with
Pool Time's navy (#18245B) and site phone. Then `pp_forms.py --only "Pool Time" --apply` hooks it to Website Form Fill.

    python3 scripts/pt_site_form.py            # plan
    python3 scripts/pt_site_form.py --apply
"""
from __future__ import annotations

import argparse
import copy
import json

import requests

from _common import ROOT, keep_redirect, load_dotenv
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

SRC_LOC, SRC_FORM = "DeSfqW31OleIiU7eUt35", "eV0Jsarv8dTp59rEiZv5"   # Bonneville Main Website Form
LOC, NAME = "Ue1ELGKBmfCpt5dyLGoy", "Main Website Form"
PHONE = "(951) 577-1195"   # number the site shows next to the form
NAVY = "18245BFF"
SERVICES_OPT = ["Weekly Pool Service", "Commercial Pool Service", "Equipment Repair", "Equipment Installation",
                "Green To Clean", "Other"]
FIELDS = {  # fieldKey: (name, dataType, options)
    "contact.service_needed": ("Service Needed", "SINGLE_OPTIONS", SERVICES_OPT),
    "contact.are_you_a_new_customer": ("Are You A New Customer?", "RADIO", ["Yes", "No"]),
}


def latest(a: Agency, fid: str) -> dict:
    d = a.get(BACKEND, f"/forms/{fid}")
    d = d.get("form", d)
    vh = sorted(d.get("versionHistory") or [], key=lambda v: v.get("updatedAt", ""))
    if vh:
        d["formData"] = requests.get(vh[-1]["formDataDownloadUrl"], timeout=30).json()
    return d


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    src = latest(a, SRC_FORM)
    cfs = a.get(SERVICES, f"/locations/{LOC}/customFields").get("customFields", [])
    mine = {f.get("fieldKey"): f for f in cfs}
    existing = [f for f in a.forms(LOC) if f.get("name") == NAME]
    print("existe:", [f.get("_id") or f.get("id") for f in existing])
    for key, (name, dt, opts) in FIELDS.items():
        if key not in mine:
            print("cria campo", name, dt, opts)
            if args.apply:
                res = a.call("POST", SERVICES, f"/locations/{LOC}/customFields",
                             body={"name": name, "dataType": dt, "placeholder": "", "position": 0, "model": "contact",
                                   "options": opts})
                mine[key] = res.get("customField") or res
                print("  ✓", mine[key].get("id"), mine[key].get("fieldKey"))
    fd = copy.deepcopy(src["formData"])
    form = fd["form"]
    by = {f.get("tag"): f for f in form["fields"]}
    tmpl = by["PK9IHoSdesbG5wqe5IYP"]   # custom text field in the source, used as the base for the 2 new ones

    def custom(key: str, label: str, typ: str, placeholder: str) -> dict:
        name, dt, opts = FIELDS[key]
        cf = mine.get(key, {"id": "<novo>"})
        f = copy.deepcopy(tmpl)
        for k in ("dateAdded", "dateUpdated", "standard"):
            f.pop(k, None)
        f.update(tag=cf["id"], id=cf["id"], locationId=LOC, fieldKey=key, label=label, name=name, fieldName=name,
                 dataType=dt, type=typ, picklistOptions=opts, placeholder=placeholder, required=True,
                 hiddenFieldQueryKey=key.split(".")[1])
        return f

    by["full_name"].update(label="Name", placeholder="Full Name")
    by["phone"].update(label="Phone", placeholder="Phone Number", enableCountryPicker=True)
    by["email"].update(label="Email", placeholder="Email Address")
    by["postal_code"].update(label="Zip Code", placeholder="Zip Code")
    by["button"]["label"] = '<p style="text-align: center;padding-left: 0px!important;"><strong>SUBMIT</strong></p>'
    by["button"].update(bgColor=NAVY, background="#18245BFF")
    form["fields"] = [by["full_name"],
                      custom("contact.service_needed", "Service Needed", "single_options", "Select One"),
                      by["phone"], by["postal_code"], by["email"],
                      custom("contact.are_you_a_new_customer", "Are You A New Customer?", "radio", ""),
                      by["terms_and_conditions"], by["button"], by["header"]]
    fs = form.get("fieldStyle") or {}
    fs.setdefault("border", {}).update(color=NAVY, radius=10)
    form["formAction"].update(actionType="2", redirectUrl="", thankyouText=(
        f"Thanks! We got your request and will reach out shortly. Need us sooner? Call {PHONE}."))
    form["formAction"].pop("redirect_url", None)
    form["emailNotificationsConfig"] = form.get("emailNotificationsConfig") or {}
    form["showSubmissionInConversationsFeed"] = True
    s = json.dumps(fd)
    assert SRC_LOC not in s and "915-8582" not in s and "Bonneville" not in s, "sobrou dado da Bonneville"
    print("campos:", [(f.get("label"), f.get("tag"), f.get("type")) for f in form["fields"]])
    print("obrigado:", form["formAction"]["thankyouText"])
    if not args.apply or existing:
        return 0
    res = a.call("POST", BACKEND, "/forms/", body={"name": NAME, "locationId": LOC, "formData": keep_redirect(fd)})
    fid = (res.get("form") or res).get("_id") or (res.get("form") or res).get("id")
    print("✓ form", fid)
    bk = ROOT / "backup" / "pool-time"
    bk.mkdir(parents=True, exist_ok=True)
    (bk / f"form-{fid}-created.json").write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
