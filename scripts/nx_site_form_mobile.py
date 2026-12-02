#!/usr/bin/env python3
"""NorTex site form ("New Website Form", nortexpools.com): mobile labels/placeholders were the builder's dark defaults
(#344054 on the navy box) while desktop is white (Vikkar, 02/12). Copies the desktop colors to the mobile ones.

    python3 scripts/nx_site_form_mobile.py          # plan
    python3 scripts/nx_site_form_mobile.py --apply  # GET + backup + POST (keep_redirect)
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time

from _common import ROOT, keep_redirect, load_dotenv
from bv_service_forms import latest_form_data

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

FORM = "oXWnLdsRNgpoUXUqIQE6"
SWAP = {"#344054FF": "#FFFFFFFF", "#464D5FFF": "#FFFFFFFF", "#667085FF": "#9BA4A8FF"}


def fix(fd: dict) -> dict:
    fd = copy.deepcopy(fd)
    f = fd["form"]
    fs = f["fieldStyle"]
    fs["mobileLabelColor"] = fs.get("labelColor", "FFFFFFFF")
    fs["mobilePlaceholderColor"] = fs.get("placeholderColor", "9BA4A8FF")
    fs.setdefault("shortLabel", {})["mobileColor"] = fs["shortLabel"].get("color", "FFFFFFFF")
    css = f.get("mobileFieldCSS") or ""
    for a, b in SWAP.items():
        css = css.replace(a, b)
    f["mobileFieldCSS"] = css
    return fd


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    form, fd = latest_form_data(a, FORM)
    new = fix(fd)
    print("mobile label", fd["form"]["fieldStyle"].get("mobileLabelColor"), "->", new["form"]["fieldStyle"]["mobileLabelColor"])
    print("mobile css dark left:", [c for c in SWAP if c in new["form"]["mobileFieldCSS"]])
    if not args.apply:
        return 0
    bdir = ROOT / "backup" / "nortex-pools"
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / f"{FORM}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps({"form": form, "formData": fd}))
    a.call("POST", BACKEND, f"/forms/{FORM}", body={"name": form["name"], "formData": keep_redirect(new)})
    print("saved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
