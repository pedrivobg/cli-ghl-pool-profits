#!/usr/bin/env python3
"""Smart Chem Pools: address fields on the "Free Guide Request" form (4OZTRDPUfiNjqdnJrGc2, page /free-guide/).

Steve (Basecamp "Website Mockup!", 23/12) : the e-book page asks for an address to verify the service area, but the
form had no address field. Success Team asked me in the ClickUp DM (80140076493667). The address group (Street, City,
State, Postal code; all required) is copied from the account's own "Landing Page - Optin Form" (YxQg33piNlccQHna5PnY)
and inserted after Email. Backup in backup/smart-chem-pools/.

    python3 scripts/sc_guide_address.py [--apply]
"""
from __future__ import annotations

import argparse
import copy
import json
import time

import requests

from _common import ROOT, keep_redirect, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, Agency  # noqa: E402

FORM = "4OZTRDPUfiNjqdnJrGc2"
SOURCE = "YxQg33piNlccQHna5PnY"
TAGS = ["group_address", "address", "city", "state", "postal_code"]


def latest(a: Agency, fid: str) -> tuple[dict, dict]:
    f = a.call("GET", BACKEND, f"/forms/{fid}")
    f = f.get("form", f)
    vh = sorted(f.get("versionHistory") or [], key=lambda v: v.get("updatedAt", ""))
    fd = f["formData"]
    if vh and vh[-1].get("formDataDownloadUrl"):
        fd = requests.get(vh[-1]["formDataDownloadUrl"], timeout=30).json()
    return f, fd


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    a = Agency()
    f, fd = latest(a, FORM)
    fields = fd["form"]["fields"]
    have = {x.get("tag") for x in fields}
    if "address" in have:
        print("already has address:", [x.get("tag") for x in fields])
        return
    _, src = latest(a, SOURCE)
    add = [copy.deepcopy(x) for x in src["form"]["fields"] if x.get("tag") in TAGS]
    for x in add:
        if x.get("tag") == "group_address":
            x["label"] = "Your address (to confirm we service your area)"
    at = next(i for i, x in enumerate(fields) if x.get("tag") == "email") + 1
    new = copy.deepcopy(fd)
    new["form"]["fields"] = fields[:at] + add + fields[at:]
    print("before:", [x.get("tag") for x in fields])
    print("after: ", [x.get("tag") for x in new["form"]["fields"]])
    if not args.apply:
        return
    bk = ROOT / "backup" / "smart-chem-pools"
    bk.mkdir(parents=True, exist_ok=True)
    (bk / f"form-{FORM}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps({"name": f["name"], "formData": fd}, indent=1))
    a.call("POST", BACKEND, f"/forms/{FORM}", body={"name": f["name"], "formData": keep_redirect(new)})
    print("saved")


if __name__ == "__main__":
    main()
