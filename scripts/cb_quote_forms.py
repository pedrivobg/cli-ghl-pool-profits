#!/usr/bin/env python3
"""Cleverblu: Nomar's quote form changes (Basecamp upload 10550875653, item 2) on the 3 CRM quote forms of the site.

    python3 scripts/cb_quote_forms.py            # plan
    python3 scripts/cb_quote_forms.py --apply

Forms: Home Page Quote Form (home, /contact/), Service Page Quote Form (service pages), Hero Quick Quote Form.
- First name, Last name and "What do you need?" required (Hero gets Last name too).
- Address split: Street (optional, standard address) / City (required) / ZIP (required); the custom "Service address"
  field leaves the forms (the field and its old values stay on the contacts).
- "Property type" required: Home / Commercial (existing custom field contact.property_type, options replaced).
- "What do you need?" options replaced by Nomar's 14 (custom field + each form's picklist/calculatedOptions).
- Consent (terms_and_conditions) untouched. The text above the form, the instant-price link next to it and the
  pricing text are on the WordPress pages (Atif).
GET the newest version file + backup before every write; keep_redirect on save.
"""
from __future__ import annotations

import argparse
import copy
import json
import time

from _common import ROOT, keep_redirect, load_dotenv
from pt_site_form import latest
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC = "Sk6BacCVS1fHPfcuAmOU"
FORMS = {"ba84SsP4md0isPMUEm9w": "Home Page Quote Form", "RDgLaKxgt88ABOWLacEV": "Service Page Quote Form",
         "NPxmAA4D5ilIr12vmq14": "Hero Quick Quote Form"}
NEED = "1IMgSGOO2uDmMVFAmHXb"          # What Do You Need? (contact.what_do_you_need)
PTYPE = "l3qJeKWHC2g5sVuQgPGY"         # Property Type (contact.property_type)
OLD_ADDR = "18ase8puCC1ZzVRZSdWS"      # Service address (custom, single line)
NEED_OPTS = ["Repair", "Equipment upgrade", "Filter replacement", "Heater tune-up", "Weekly service", "One-time clean",
             "Green pool cleanup", "Acid wash", "New pool start-up", "Main drain cover replacement",
             "Pool inspection (buying or selling a home)", "Pool class", "Commercial service", "Other"]
PTYPE_OPTS = ["Home", "Commercial"]
TEMPLATE_FORM = "ZvbHfaB0wl4StyB7cGio"  # Appointment Booking Form: standard address / city / postal_code fields
BDIR = ROOT / "backup" / "cleverblu"


def set_opts(f: dict, opts: list[str]) -> None:
    f["picklistOptions"] = list(opts)
    f["calculatedOptions"] = [{"calculatedValue": "", "label": o} for o in opts]  # the widget renders these
    if "options" in f:
        f["options"] = list(opts)


def put_field(a: Agency, fid: str, opts: list[str], stamp: str) -> None:
    cf = a.call("GET", SERVICES, f"/locations/{LOC}/customFields/{fid}")["customField"]
    (BDIR / f"field-{fid}-{stamp}.json").write_text(json.dumps(cf))
    if cf.get("picklistOptions") == opts:
        return
    a.call("PUT", SERVICES, f"/locations/{LOC}/customFields/{fid}",
           body={"name": cf["name"], "dataType": cf["dataType"], "placeholder": cf.get("placeholder", ""),
                 "position": cf.get("position", 0), "options": list(opts)})


def rebuild(fields: list[dict], std: dict[str, dict], hero: bool) -> list[dict]:
    by = {f.get("tag"): f for f in fields}
    first, need = by["first_name"], by[NEED]
    last = by.get("last_name") or dict(copy.deepcopy(first), tag="last_name", hiddenFieldQueryKey="last_name",
                                       label="Last Name", placeholder="Last Name", title="Last Name")
    first.update(required=True)
    last.update(required=True)
    need.update(required=True, label="What do you need?")
    set_opts(need, NEED_OPTS)
    ptype = copy.deepcopy(need)
    for k in ("dateAdded", "dateUpdated", "id", "fieldKey", "name", "fieldName"):
        ptype.pop(k, None)
    ptype.update(tag=PTYPE, id=PTYPE, fieldKey="contact.property_type", name="Property Type",
                 fieldName="Property Type", label="Property type", placeholder="Home or commercial?",
                 hiddenFieldQueryKey="property_type", required=True)
    set_opts(ptype, PTYPE_OPTS)
    street = dict(copy.deepcopy(std["address"]), label="Street address", placeholder="Street address", required=False)
    city = dict(copy.deepcopy(std["city"]), label="City", placeholder="City", required=True)
    zipf = dict(copy.deepcopy(std["postal_code"]), label="ZIP code", placeholder="ZIP code", required=True)
    for f in (street, city, zipf):
        f.pop("active", None)
        f["hidden"] = False
    order = [first, last, by["phone"], by["email"], need, ptype, street, city, zipf]
    for tag in ("DlUpM5QeQqUvAvhQbnAr", "drvaTO6cVr7UCDZ6ZzGo"):   # pool description, photo (Home/Service only)
        if tag in by:
            order.append(by[tag])
    used = {id(f) for f in order} | {id(by.get(OLD_ADDR))}
    rest = [f for f in fields if id(f) not in used and f.get("tag") not in ("last_name", PTYPE, "address", "city",
                                                                              "postal_code")]
    return order + rest   # terms_and_conditions, submit, h1 keep their order


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    BDIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    std = {f["tag"]: f for f in latest(a, TEMPLATE_FORM)["formData"]["form"]["fields"]
           if f.get("tag") in ("address", "city", "postal_code")}
    if args.apply:
        put_field(a, NEED, NEED_OPTS, stamp)
        put_field(a, PTYPE, PTYPE_OPTS, stamp)
    bad = 0
    for fid, name in FORMS.items():
        g = latest(a, fid)
        fd = g["formData"]
        new = rebuild(fd["form"]["fields"], std, "Hero" in name)
        print(f"== {name}: " + " · ".join(f"{f.get('label') or f.get('tag')}{'*' if f.get('required') else ''}"
                                          for f in new if f.get("type") not in ("submit", "h1")))
        if not args.apply:
            continue
        (BDIR / f"form-{fid}-{stamp}.json").write_text(json.dumps(g))
        fd["form"]["fields"] = new
        a.call("POST", BACKEND, f"/forms/{fid}", body={"name": g.get("name"), "formData": keep_redirect(fd)})
        time.sleep(6)
        now = latest(a, fid)["formData"]["form"]["fields"]
        tags = [f.get("tag") for f in now]
        req = {f.get("tag") for f in now if f.get("required")}
        need = next(f for f in now if f.get("tag") == NEED)
        ok = (tags[:9] == ["first_name", "last_name", "phone", "email", NEED, PTYPE, "address", "city", "postal_code"]
              and {"first_name", "last_name", NEED, PTYPE, "city", "postal_code"} <= req and "address" not in req
              and OLD_ADDR not in tags and [o["label"] for o in need.get("calculatedOptions") or []] == NEED_OPTS)
        bad += not ok
        print(f"   {'✓ saved' if ok else '✗ CHECK'}: {tags}")
    if args.apply:
        for fid, opts in ((NEED, NEED_OPTS), (PTYPE, PTYPE_OPTS)):
            got = a.call("GET", SERVICES, f"/locations/{LOC}/customFields/{fid}")["customField"].get("picklistOptions")
            bad += got != opts
            print(f"   field {fid}: {got}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
