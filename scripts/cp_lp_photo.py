#!/usr/bin/env python3
"""Clear Pool Solutions Tucson: optional photo upload on the 2 Google Ads LP forms (Derek, Basecamp 30/11).

Adds the account's existing FILE_UPLOAD contact field "Pool photo" (contact.pool_photo) as an OPTIONAL field right
before the T&C checkbox on "FORM - GOOGLE ADS - WEEKLY POOL SERVICE" and "FORM - GOOGLE ADS - PUMP & HEATER REPAIRS".
Field shape copied from the live Cleverblu quote form (up to 3 images, 3 MB each, .png/.jpeg/.jpg). Reads the newest
version file (GET lags), backs it up, keeps redirect_url (keep_redirect). Nothing else changes.

    python3 scripts/cp_lp_photo.py            # plan
    python3 scripts/cp_lp_photo.py --apply
"""
from __future__ import annotations

import argparse
import copy
import time

from _common import keep_redirect, load_dotenv
from bv_service_forms import latest_form_data
from cp_lp_launch import LOC, backup

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

FORMS = ["ZxZ4nQ9fAszP8FGBxF3Y", "UgAUSMUpN8pzIXJLeMR9"]
FIELD = "iqfMZxtP0GTdpVoVX0zZ"  # Pool photo (FILE_UPLOAD)
PH = "Optional: add photos of your pool or equipment"


def photo_field(cf: dict) -> dict:
    return {"id": cf["id"], "tag": cf["id"], "Id": cf["id"], "type": "file_upload", "dataType": "FILE_UPLOAD",
            "label": "Photos (optional)", "name": cf["name"], "fieldKey": cf["fieldKey"],
            "hiddenFieldQueryKey": cf["fieldKey"].split(".")[-1], "parentId": cf.get("parentId"), "locationId": LOC,
            "model": "contact", "documentType": "field", "standard": False, "required": False, "showInForms": True,
            "isPrivate": True, "isMultiFileAllowed": True, "isMultipleFile": True, "multipleFilesAllowed": True,
            "maxFileLimit": 3, "multiFileLimit": 3, "maxFileSize": 3, "picklistOptions": [".png", ".jpeg", ".jpg"],
            "placeholder": PH, "preview": f"<span style=\"color: #000000;\">{PH}</span>", "description": ""}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    cf = next(c for c in a.custom_fields(LOC) if c["id"] == FIELD)
    assert cf.get("dataType") == "FILE_UPLOAD", cf
    for fid in FORMS:
        f, fd = latest_form_data(a, fid)
        fields = fd["form"]["fields"]
        if any(x.get("tag") == FIELD for x in fields):
            print(f["name"], "já tem o campo")
            continue
        pos = next(i for i, x in enumerate(fields) if x.get("type") in ("terms_and_conditions", "submit"))
        print(f["name"], "→ Photos (optional) na posição", pos, "de", len(fields))
        if not args.apply:
            continue
        backup(f"form-{fid}-photo", {"form": f, "formData": fd})
        new = copy.deepcopy(fd)
        new["form"]["fields"].insert(pos, photo_field(cf))
        a.call("POST", BACKEND, f"/forms/{fid}", body={"name": f["name"], "formData": keep_redirect(new)})
    if args.apply:
        time.sleep(15)
        for fid in FORMS:
            f, fd = latest_form_data(a, fid)
            fl = fd["form"]["fields"]
            ph = [x for x in fl if x.get("tag") == FIELD]
            print(f["name"], "photo:", bool(ph), "required:", ph and ph[0].get("required"),
                  "redirect_url:", bool(fd["form"].get("formAction", {}).get("redirect_url")),
                  [x.get("label") or x.get("type") for x in fl])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
