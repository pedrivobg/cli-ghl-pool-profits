#!/usr/bin/env python3
"""Automatic A2P submission (Pedro 29/12: "e para deixar automatico"). STANDING APPROVAL from Pedro for the paid first
submission of a client account, any age, in Pool Profits and Pool Duck, when every check below passes. No click, no e-mail.

    python3 scripts/pp_a2p_auto.py letter -n "<account>" --legal "<name>" --ein <EIN> --address "<street>" --zip <zip> --src "CP575B 16/10/2026"
        # values typed FROM the IRS letter; compared with the account profile; a match goes to config/a2p_irs_ok.json
        # (no client data is stored, only the letter type and the date of the check)
    python3 scripts/pp_a2p_auto.py run [--dry]          # every listed account not submitted yet; daily round, step 2
    GHL_AGENCY=poolduck python3 scripts/pp_a2p_auto.py run

Checks before paying: letter matches (legal name, EIN, address), nothing submitted before, number, full profile, live
privacy/terms/contact pages, GHL compliance review 100%. A REJECTED or FAILED registration is never resubmitted here.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time

from _common import ROOT, load_dotenv, slugify

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency, match_location  # noqa: E402
import pp_a2p  # noqa: E402
from pp_new_account import a2p_site, live  # noqa: E402

CFG = ROOT / "config" / "a2p_irs_ok.json"
norm = lambda s: re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()  # noqa: E731  case and punctuation only


def letter(a: Agency, args) -> int:
    loc = match_location(a.locations(), args.name) or sys.exit(f"not found: {args.name}")
    f = a.location(loc["id"])
    ein = re.sub(r"\D", "", (f.get("businessInformation") or {}).get("registrationNumber") or "")
    diff = [k for k, x, y in (("legal name", norm(args.legal), norm(f.get("legalBusinessName"))),
                              ("EIN", re.sub(r"\D", "", args.ein), ein),
                              ("address", norm(args.address), norm(f.get("address"))),
                              ("zip", args.zip[:5], (f.get("postalCode") or "")[:5])) if not x or x != y]
    if diff:
        print(f"{f['name']}: profile does NOT match the letter: {', '.join(diff)} → fix the profile first")
        return 1
    cfg = json.loads(CFG.read_text())
    cfg["accounts"][loc["id"]] = f"{f['name'].strip()}: {args.src}, matched {dt.date.today().isoformat()}"
    CFG.write_text(json.dumps(cfg, indent=1, ensure_ascii=False) + "\n")
    print(f"{f['name']}: matches the letter ✓ (saved)")
    return 0


def prep_site(a: Agency, lid: str, name: str, dry: bool) -> str:
    """The domain of the A2P website (go.<domain>), with the snapshot leftovers fixed at any account age: privacy step
    /privacy-policy-440453 -> /privacy-policy (404 otherwise, WP Pools 31/12) and empty Privacy/Terms custom values."""
    site = (a2p_site(a, lid)[0] or "").rstrip("/").lower()
    if not site:
        return ""
    for f in a.call("GET", SERVICES, "/funnels/funnel/list", params={"locationId": lid}).get("funnels", []):
        for st in f.get("steps", []) if "a2p" in (f.get("name") or "").lower() else []:
            if re.fullmatch(r"/privacy-policy-\d+", st.get("url") or ""):
                print(f"{name}: privacy page {st['url']} -> /privacy-policy{' (dry)' if dry else ''}")
                if not dry:
                    cur = a.call("GET", BACKEND, f"/funnels/funnel/{f['_id']}/step/{st['id']}")["data"]
                    pp_a2p.backup(slugify(name), f"a2p-step-{st['id']}.json", cur)
                    a.call("PUT", BACKEND, f"/funnels/funnel/step/{f['_id']}", body={
                        **cur, "sequence": str(cur["sequence"]), "stepId": st["id"], "url": "/privacy-policy",
                        "locationId": lid, "funnelId": f["_id"]})
                    time.sleep(30)  # the live domain picks the new path up in under a minute
    return site


def fill_links(a: Agency, lid: str, name: str, site: str) -> None:
    for cv in a.custom_values(lid):
        path = {"privacy policy": "privacy-policy", "terms of use": "terms-of-use"}.get((cv.get("name") or "").strip().lower())
        if path and not cv.get("value"):
            a.call("PUT", SERVICES, f"/locations/{lid}/customValues/{cv['id']}",
                   body={"name": cv["name"], "value": f"{site}/{path}"})
            print(f"{name}: custom value {cv['name']} -> {site}/{path}")


def run(a: Agency, dry: bool) -> int:
    mine = {l["id"]: l for l in a.locations()}
    for lid in json.loads(CFG.read_text())["accounts"]:
        if lid not in mine:
            continue  # the other agency
        name = mine[lid]["name"]
        try:
            st = pp_a2p.status_row(a, mine[lid])
            if st["brand"] or st["campaign"]:
                print(f"{name}: brand {st['brand'] or '—'}, campaign {st['campaign'] or '—'} {st['campaign_errors'] or ''}")
                continue
            full, tw = a.location(lid), pp_a2p.twilio(a, lid)
            site = prep_site(a, lid, name, dry)  # the A2P website's own domain, never the client's main website
            wait = [f"profile: {', '.join(st['profile_missing'])}"] if st["profile_missing"] else []
            wait += [] if st["numbers"] else ["number"]
            pages = ("privacy-policy", "terms-of-use", "contact-us")
            if not site or not all(live(f"{site}/{p}") for p in pages):
                wait.append(f"site ({site or 'no domain connected'})")
            if wait:
                print(f"{name}: waiting on {'; '.join(wait)}")
                continue
            rev = pp_a2p.compliance_review(a, lid, site)
            if not rev.get("isCompliant"):
                bad = [c.get("label") for c in rev.get("checks", []) if not c.get("passed")] + rev.get("errors", [])
                print(f"{name}: compliance review failed {bad} → fix, not submitted")
                continue
            if dry:
                print(f"{name}: READY ({rev.get('passedChecks')}/{rev.get('totalChecks')}), would submit")
                continue
            fill_links(a, lid, name, site)
            pp_a2p.backup(slugify(full["name"]), "twilio-accounts-before-submit.json", tw)
            cd = pp_a2p.build_campaign(a, full, site, rev.get("optInValidationId", ""))
            a.call("PUT", pp_a2p.BACKEND, f"/phone-system/twilio-accounts?locationId={lid}", body={"campaignDetails": cd})
            a.call("POST", pp_a2p.ISV, f"/compliance/{full['companyId']}/standard-registration/{lid}?brandType=standard")
            print(f"{name}: SUBMITTED ({rev.get('passedChecks')}/{rev.get('totalChecks')}) → {pp_a2p.status_row(a, mine[lid])['brand']}")
        except Exception as e:  # noqa: BLE001
            print(f"{name}: ERROR {str(e)[:250]}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["letter", "run"])
    p.add_argument("-n", "--name")
    for k in ("legal", "ein", "address", "zip", "src"):
        p.add_argument(f"--{k}", default="")
    p.add_argument("--dry", action="store_true")
    args = p.parse_args()
    a = Agency()
    if args.cmd == "letter":
        return letter(a, args) if args.name and args.src else sys.exit("letter needs -n and the letter values")
    return run(a, args.dry)


if __name__ == "__main__":
    raise SystemExit(main())
