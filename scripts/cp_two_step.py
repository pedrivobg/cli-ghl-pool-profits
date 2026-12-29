#!/usr/bin/env python3
"""Clear Pool Solutions Tucson: two-step form for the Weekly Pool Service LP (Val, ClickUp 86bc6vvha, 29/12).

    python3 scripts/cp_two_step.py            # plan
    python3 scripts/cp_two_step.py --apply

Step 1 = "FORM - GOOGLE ADS - WEEKLY 2-STEP (STEP 1)": Full Name, Phone, Property Address, ZIP Code (all required) +
the same SMS consent and CTA as the live Weekly form (ZxZ4…). It joins the trigger of "AdWords Form - New Lead" (card in
New Lead, Derek, SMS/e-mail alert, "Add to Google Ads" conversion, thank-you text) and of "Google Ads LP Weekly - Tags",
exactly like the live Weekly form, so the lead and the conversion exist right after step 1. It redirects to the step-2
page with ?phone=&full_name= (the typed values).

Step 2 = "FORM - GOOGLE ADS - WEEKLY 2-STEP (STEP 2)": hidden Phone (filled from ?phone=, plus sticky contact) and
Full Name, optional Email and Pool Photos, "Skip this step" link → thank-you page; submit → thank-you page. It is in NO
workflow: the submission only updates the same contact (account matches by email, then phone; duplicates off), so no
second card, alert or conversion. Abandoning step 2 loses nothing.
GET + backup before every write; keep_redirect on every save.
"""
from __future__ import annotations

import argparse
import copy
import time

from _common import keep_redirect, load_dotenv
from cp_lp_launch import LOC, backup, main_trigger
from sc_ads_launch import latest_form, save_form

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

BASE = "ZxZ4nQ9fAszP8FGBxF3Y"  # FORM - GOOGLE ADS - WEEKLY POOL SERVICE (live)
MAIN, TAGS_FLOW = "AdWords Form - New Lead", "Google Ads LP Weekly - Tags"
STEP1, STEP2 = "FORM - GOOGLE ADS - WEEKLY 2-STEP (STEP 1)", "FORM - GOOGLE ADS - WEEKLY 2-STEP (STEP 2)"
STEP2_PAGE = "https://go.clearpooltucson.com/weekly-pool-service-details"
THANKS = "https://go.clearpooltucson.com/weekly-pool-service-thank-you"
REDIRECT1 = STEP2_PAGE + "?phone={{contact.phone}}&full_name={{contact.name}}"


def by_tag(fd: dict) -> dict:
    return {x["tag"]: x for x in fd["form"]["fields"]}


def step1(base: dict) -> dict:
    fd = copy.deepcopy(base)
    b = by_tag(fd)
    fd["form"]["fields"] = [copy.deepcopy(b[k]) for k in
                            ("full_name", "phone", "address", "postal_code", "terms_and_conditions", "button")]
    fd["form"]["formAction"] = {**fd["form"]["formAction"], "actionType": "1",
                                "redirectUrl": REDIRECT1, "redirect_url": REDIRECT1}
    return keep_redirect(fd)


def step2(base: dict) -> dict:
    fd = copy.deepcopy(base)
    b = by_tag(fd)
    name, phone, email, photo, button = (copy.deepcopy(b[k]) for k in
                                         ("full_name", "phone", "email", "iqfMZxtP0GTdpVoVX0zZ", "button"))
    name.update(hidden=True, required=False)
    phone.update(hidden=True, required=False)
    email.update(required=False, label="Email Address (optional)", placeholder="Email Address")
    photo.update(label="Pool Photos (optional)")
    button["label"] = "<p>SEND MY DETAILS</p>"
    intro = {"tag": "header_step2", "type": "h1", "label":
             '<p style="text-align:center"><span style="font-size:20px"><strong>Thanks! Your request is in.</strong>'
             '</span></p><p style="text-align:center"><span style="font-size:15px">Want a faster, more accurate quote? '
             'Add your email and a few photos of your pool (optional).</span></p>', "fieldWidthPercentage": 100}
    skip = {"tag": "skip_step2", "type": "h1", "label":
            f'<p style="text-align:center"><a href="{THANKS}" target="_top"><span style="font-size:14px">Skip this step &rarr;</span></a></p>',
            "fieldWidthPercentage": 100}
    fd["form"]["fields"] = [intro, name, phone, email, photo, button, skip]
    fd["form"]["stickyContact"] = True
    fd["form"]["formAction"] = {**fd["form"]["formAction"], "actionType": "1",
                                "redirectUrl": THANKS, "redirect_url": THANKS}
    return keep_redirect(fd)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    if not a.location(LOC)["name"].lower().startswith("clear pool solutions tucson"):
        raise SystemExit("sub-conta errada")
    base = latest_form(a, BASE)["formData"]
    existing = {f["name"]: f["_id"] for f in
                a.call("GET", BACKEND, "/forms/", params={"locationId": LOC, "limit": 100}).get("forms", [])}
    ids = {}
    for name, fd in ((STEP1, step1(base)), (STEP2, step2(base))):
        fid = existing.get(name)
        print(f"   {name}: {'existe ' + fid if fid else 'cria'} · {[x['tag'] for x in fd['form']['fields']]}"
              f" · redirect {fd['form']['formAction']['redirect_url']}")
        if not args.apply:
            continue
        if fid:
            backup(f"form-{fid}", latest_form(a, fid))
        else:
            fid = a.call("POST", BACKEND, "/forms/", body={"name": name, "locationId": LOC, "formData": fd})["form"]["_id"]
            time.sleep(5)
        save_form(a, fid, name, fd)  # create drops redirect_url
        ids[name] = fid
        print(f"   ✓ {fid} https://api.leadconnectorhq.com/widget/form/{fid}")
    flows = {w["name"]: w["id"] for w in a.workflows(LOC)}
    for flow in (MAIN, TAGS_FLOW):
        print(f"   gatilho {flow}:")
        main_trigger(a, flows[flow], [ids.get(STEP1)] if args.apply else [], args.apply)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
