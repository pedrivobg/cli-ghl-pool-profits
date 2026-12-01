#!/usr/bin/env python3
"""Sunwave: restyle "Appointment Booking Form (main website form)" (rmFOzV8BQgfa50WYKWxm) to match sunwavepros.com
(Chris 1/12). The form sits on the site's teal card (rgba(1,150,195,.78), heading Cabin white) → white labels (Outfit),
white inputs radius 10, orange CTA like "SCHEDULE POOL SERVICE" (#FD7601, Outfit 600 uppercase, radius 10). Also fixes
the thank-you text (was the NPS one, "We appreciate your feedback!") and the placeholder redirect_url. Fields untouched.

    python3 scripts/sw_site_form_style.py            # plan
    python3 scripts/sw_site_form_style.py --apply
"""
from __future__ import annotations

import argparse
import json
import time

import requests

from _common import ROOT, keep_redirect, load_dotenv
from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

FID, SLUG = "rmFOzV8BQgfa50WYKWxm", "sunwave-pool-pros"
ORANGE, PHONE = "FD7601", "(689) 312-9063"
FONT = "Outfit"
THANKS = ("<p style='font-family: Outfit, sans-serif; font-size: 20px; font-weight: 600; line-height: 28px; "
          "text-align: center; margin: 0; color: #0B2A33;'>Thanks! We got your request.</p>"
          "<p style='font-family: Outfit, sans-serif; font-size: 16px; line-height: 24px; text-align: center; "
          f"margin: 8px 0 0; color: #0B2A33;'>We'll reach out shortly. Need us sooner? Call {PHONE}.</p>")
CUSTOM = f"""@import url('https://fonts.googleapis.com/css?family=Outfit:400,500,600,700&display=swap');
#_builder-form label, #_builder-form .form-builder--item label {{ color: #FFFFFF !important; font-family: '{FONT}', sans-serif !important; font-size: 15px !important; font-weight: 500 !important; }}
#_builder-form input, #_builder-form .multiselect__tags {{ font-family: '{FONT}', sans-serif !important; font-size: 16px !important; color: #0B2A33 !important; }}
#_builder-form input[type=text][class=form-control], #_builder-form input[type=tel], #_builder-form input[type=email] {{ background-color: #FFFFFF !important; border-radius: 10px !important; padding: 14px 16px !important; }}
#_builder-form .iti--allow-dropdown input, #_builder-form .iti--allow-dropdown input[type=tel] {{ padding-left: 62px !important; }}
#_builder-form .input-icon + input, #_builder-form .icon-container input {{ padding-left: 40px !important; }}
#_builder-form ::placeholder {{ color: #8A94A6 !important; font-family: '{FONT}', sans-serif !important; }}
#_builder-form button[type=submit], #_builder-form .btn-dark {{ background-color: #{ORANGE} !important; color: #FFFFFF !important; font-family: '{FONT}', sans-serif !important; font-weight: 600 !important; font-size: 20px !important; text-transform: uppercase !important; border-radius: 10px !important; }}
#_builder-form button[type=submit]:hover {{ filter: brightness(0.95); }}
#_builder-form button[type=submit] p {{ font-family: '{FONT}', sans-serif !important; margin: 0; }}"""


def latest(a: Agency) -> dict:
    d = a.get(BACKEND, f"/forms/{FID}")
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
    d = latest(a)
    bdir = ROOT / "backup" / SLUG
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / f"form-{FID}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(d, indent=1))
    fd = d["formData"]
    f = fd["form"]
    fs = f["fieldStyle"]
    fs.update({"bgColor": "FFFFFF", "labelColor": "FFFFFF", "labelFontFamily": FONT, "labelFontSize": 15,
               "labelFontWeight": "500", "placeholderColor": "8A94A6", "placeholderFontFamily": FONT,
               "placeholderFontSize": "16"})
    fs["border"].update({"radius": 10})
    fs["padding"] = {"bottom": 14, "left": "16", "right": "16", "top": 14}
    css = f.get("fieldCSS") or ""
    for old, new in (("#F7FAFC", "#FFFFFF"), ("border-radius: 5px", "border-radius: 10px"),
                     ("padding: 18px 32px 18px 32px", "padding: 14px 16px 14px 16px"),
                     ("color: #000000;", "color: #FFFFFF;"), ("'roboto'", f"'{FONT}'"),
                     ("color: #undefined", "color: #0B2A33"), ("#AFB8BC", "#8A94A6")):
        css = css.replace(old, new)
    f["fieldCSS"] = css
    f["customStyle"] = CUSTOM
    for x in f["fields"]:
        if x.get("type") == "submit":
            x.update({"bgColor": ORANGE + "FF", "color": "FFFFFF", "fontFamily": FONT, "fontSize": 20, "weight": 600,
                      "radius": "10", "padding": {"bottom": 14, "left": 14, "right": 14, "top": 14},
                      "label": "<p>Lock In Your Time</p>"})
    f["formAction"].update({"actionType": "2", "thankyouText": THANKS, "redirectUrl": "", "redirect_url": ""})
    print("submit:", [x for x in f["fields"] if x.get("type") == "submit"][0]["label"], "| fields:",
          [x.get("tag") for x in f["fields"]])
    if not args.apply:
        return 0
    fd = keep_redirect(fd)
    a.call("POST", BACKEND, f"/forms/{FID}", body={"name": d["name"], "formData": fd})
    time.sleep(8)
    after = latest(a)["formData"]["form"]
    ok = after["fieldStyle"]["labelColor"] == "FFFFFF" and ORANGE in json.dumps(after["fields"])
    print("✓ gravado" if ok else "✗ VERIFICAR")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
