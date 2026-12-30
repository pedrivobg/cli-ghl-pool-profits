#!/usr/bin/env python3
"""New sub-account, end to end, without the private key / n8n form (Pedro 10/11: "only the DNS is left").

  pp_new_account.py -n "<name>"            plan (read-only): what is missing and what would be done
  pp_new_account.py -n "<name>" --apply    do every step that is ready
  pp_new_account.py --scan [--apply]       every sub-account created in the last 30 days
  add --submit to also send the A2P brand + campaign when everything is ready (paid, goes to the carriers)

Steps (each one only when its input exists; safe to re-run, nothing filled by hand is overwritten):
 0. Standard dashboard (pp_dashboard.py: "Pool Profits Dashboard" from the snapshot master, set as default).
 1. Onboarding survey (efErcbOr4GAKXzZ28J4S, sub-account "Pool Profits") matched by e-mail / business name
    → custom values + time zone (pp_onboarding_fill.py --apply --timezone).
 2. Business Profile for A2P from the survey: legal name, EIN, entity type, representative (title CEO,
    industry CONSUMER, region USA_AND_CANADA) — only empty fields.
    Then the representative becomes a user (admin, permissions of Capital's admin) when the account has none for that e-mail.
 3. Phone: LC Phone number + call forwarding to the business phone. Buying the FIRST number of a sub-account
    needs GHL's identity check (Persona ID + selfie, kyc-verification status "completed") — a person does it once
    in Settings → Phone Numbers; after that numbers can be bought here (local area code of the business phone).
 4. A2P site: the "New A2P Verification" website with its domain (Frank connects the domain; the client points the
    DNS: CNAME go → sites.ludicrous.cloud). The /contact-us form → the account's "Landing Page - Optin Form"
    (pp_a2p_contact_form.py; the snapshot leaves formId "none"). When /privacy-policy and /terms-of-use load → custom values
    privacy_policy / terms_of_use + campaign details (pp_a2p.py campaign).
 5. --submit: A2P standard registration when profile, campaign, number and live site are all there.
The rest of the onboarding sequence (pp_mirror → pp_forms → pp_nps → pp_fix …) stays in docs/new-account-review.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import time

import requests

from _common import ROOT, load_dotenv, slugify

load_dotenv()
from cli_anything.gohighlevel.utils.agency import SERVICES, Agency, match_location  # noqa: E402
import pp_a2p  # noqa: E402
import pp_a2p_contact_form  # noqa: E402
import pp_dashboard  # noqa: E402

ONBOARDING_LOC = "wohRifObKPEykgu17LJu"
F_BUSINESS, F_LEGAL, F_TYPE, F_EIN, F_REP = ("UUc0Lc3Bps8PZm8g5Y1I", "Er4JquP5hSCM8Jna1VOj", "1KzpDbDTP0oZ2Jvw72gZ",
                                             "fz90PpR2jFrHOTuF67nN", "ZJgSwbkWQIMnN8Hx3T9G")
BACKEND = pp_a2p.BACKEND
LINES = ["Website & GBP", "Google Ads", "Facebook Ads"]  # SOP: three numbers per client (main first)
# fewer lines when the team says so (location id -> how many numbers; Frank 20/11: WP Pools = 2, no Facebook line for now)
LINE_CAP = {"76DHw4YX0Tycmqcu1Ddb": 2}
BUY = False  # Pedro 28/12: number purchases are the team's (Frank); --buy only when someone asked Pedro to buy
IRS_OK = json.loads((ROOT / "config" / "a2p_irs_ok.json").read_text()).get("accounts", {})  # Pedro 15/12: brand = IRS letter
USER_LIKE_LOC = "0FSiPPwFKaeanOv7FUIg"  # Capital Lawn & Pool: its admin's permissions are copied to a new account's owner


def e164(v: str) -> str:
    d = re.sub(r"\D", "", v or "")
    return f"+1{d[-10:]}" if len(d) >= 10 else ""


def entity_type(answer: str, legal: str) -> str:
    t = f"{answer} {legal}".lower()
    if re.search(r"\b(inc|corp|corporation|s ?corp|c ?corp)\b", t):
        return "Corporation"
    if "partnership" in t:
        return "Partnership"
    if re.search(r"\bllc\b|limited liability", t):
        return "Limited Liability Corporation"
    return ""


def rep_from(text: str, fallback_name: str) -> dict:
    lines = [x.strip() for x in (text or "").splitlines() if x.strip()]
    if len(lines) == 1 and "," in lines[0]:  # "stephen suhr, steve@x.com, ceo, 949-444-3197" (South OC, 7/12)
        lines = [x.strip() for x in lines[0].split(",") if x.strip()]
    titles = {"ceo", "owner", "president", "founder", "co-owner", "manager", "director", "cfo", "coo"}
    email = next((x for x in lines if "@" in x), "")
    phone = next((e164(x) for x in lines if len(re.sub(r"\D", "", x)) >= 10), "")
    name = next((x for x in lines if "@" not in x and len(re.sub(r"\D", "", x)) < 7 and x.lower() not in titles),
                fallback_name or "")
    name = re.split(r"\s*[|,]\s*", name)[0].strip()  # "Greg Teets | Owner, Miracle Pools" (Miracle 29/12)
    m = re.search(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", email)
    email = m.group(0) if m else ""
    first, _, last = name.title().partition(" ") if name.islower() else name.partition(" ")
    return {"firstName": first, "lastName": last.strip(), "email": email, "phoneNumber": phone}


def find_submission(a: Agency, loc: dict) -> dict | None:
    subs = a.get(SERVICES, "/surveys/submissions", {"locationId": ONBOARDING_LOC, "limit": 100}).get("submissions", [])
    email = (loc.get("email") or "").lower()
    name = re.sub(r"\W+", "", (loc.get("name") or "").lower())
    for s in subs:  # newest first
        o = s.get("others") or {}
        if email and email == (o.get("email") or s.get("email") or "").lower():
            return s
        if name and name == re.sub(r"\W+", "", (o.get(F_BUSINESS) or "").lower()):
            return s
    return None


def a2p_site(a: Agency, loc_id: str) -> tuple[str, str]:
    """(base url of the A2P website, domain) — '' when no domain is attached yet."""
    domains = {d["id"]: d["url"] for d in a.get(SERVICES, "/funnels/domain/", {"locationId": loc_id}).get("domains", [])
               if not d.get("deleted")}
    for f in a.get(SERVICES, "/funnels/funnel/list", {"locationId": loc_id}).get("funnels", []):
        if "a2p" in (f.get("name") or "").lower() and f.get("domainId") in domains:
            dom = domains[f["domainId"]]
            return f"https://{dom.lower()}", dom  # pages answer at the root (Southern), not under the website path /pools
    return "", next(iter(domains.values()), "")


def live(url: str) -> bool:
    try:
        r = requests.get(url, timeout=20, allow_redirects=True)
        if r.status_code == 200:
            return True
        if r.status_code != 403 or "Just a moment" not in r.text:
            return False
    except requests.RequestException:
        return False
    # Cloudflare challenge (sites.ludicrous.cloud answers 403 to scripts even when live): ask a real browser
    try:
        out = subprocess.run(["node", str(ROOT / "scripts" / "js" / "page_status.js"), url], capture_output=True, text=True,
                             timeout=90).stdout
        return out.strip().startswith("200 ")
    except (OSError, subprocess.TimeoutExpired):
        return False


def process(a: Agency, loc: dict, apply: bool, submit: bool) -> list[str]:
    lid, out = loc["id"], []
    full = a.location(lid)
    say = out.append
    say(f"== {full['name']} ({lid})")

    # 0. standard dashboard (copy of the snapshot master's "Pool Profits Dashboard" as the default)
    try:
        say(f"   Dashboard: {pp_dashboard.run(a, full | {'id': lid}, apply)}")
    except Exception as e:  # noqa: BLE001
        say(f"   Dashboard: ERROR {str(e)[:200]}")

    # 1. survey → custom values + time zone
    sub = find_submission(a, full)
    o = (sub or {}).get("others") or {}
    cvs0 = {c["name"]: (c.get("value") or "").strip() for c in a.custom_values(lid)}
    fresh = full.get("timezone") == "America/Sao_Paulo" or cvs0.get("Friendly Business Name", "").lower() in ("", "none", "null")
    if sub and not fresh:
        say("   survey: account already set up — custom values left as they are")
    elif not sub:
        say("   survey: NOT FOUND (client didn't answer, or different e-mail/name) — custom values/profile by hand")
    else:
        cmd = [sys.executable, str(ROOT / "scripts" / "pp_onboarding_fill.py"), "--submission", sub["id"], "--loc", lid,
               "--timezone"] + (["--apply"] if apply else [])
        r = subprocess.run(cmd, capture_output=True, text=True)
        changed = [x.strip() for x in r.stdout.splitlines() if "→" in x]
        say(f"   survey {sub['createdAt'][:10]}: {len(changed)} custom value/time zone change(s)"
            + (" applied" if apply and changed else "") + ("" if r.returncode == 0 else f" ERROR {r.stderr[-200:]}"))

    # 2. Business Profile (A2P) from the survey — only empty fields
    if sub:
        bi = dict(full.get("businessInformation") or {})
        ar = dict(full.get("authorizedRepresentative") or {})
        body, legal = {}, (o.get(F_LEGAL) or "").strip()
        if legal and not full.get("legalBusinessName"):
            body["legalBusinessName"] = legal
        want_bi = {"registrationNumber": (o.get(F_EIN) or "").strip(), "registrationId": "EIN",
                   "type": entity_type(o.get(F_TYPE) or "", legal), "industry": "CONSUMER",
                   "regions": ["USA_AND_CANADA"], "businessNotRegistered": False}
        if any(bi.get(k) in (None, "", []) and v not in ("", None) for k, v in want_bi.items()):
            body["businessInformation"] = {**want_bi, **{k: v for k, v in bi.items() if v not in ("", None, [])}}
        rep = rep_from(o.get(F_REP) or "", o.get("full_name") or "")
        want_ar = {**rep, "title": "CEO", "position": "CEO"}
        if any(not ar.get(k) or ar.get(k) == "Other" for k in want_ar if want_ar[k]):
            body["authorizedRepresentative"] = {**want_ar, **{k: v for k, v in ar.items() if v and v != "Other"}}
        if body:
            say(f"   business profile: fill {', '.join(body)}" + (" ✓" if apply else ""))
            if apply:
                pp_a2p.backup(slugify(full["name"]), "location-before-profile.json", full)
                a.call("PUT", SERVICES, f"/locations/{lid}", body=body)
        else:
            say("   business profile: ok")

    # 2b. the representative is a user of the sub-account (alerts, tasks, contact owner) — admin, same permissions as
    #     the admin of a finished new account (USER_LIKE_LOC); first login through "Forgot password"
    rep_now = {**(full.get("authorizedRepresentative") or {}), **(body.get("authorizedRepresentative") or {})} if sub else \
        (full.get("authorizedRepresentative") or {})
    users = a.users(lid)
    email = (rep_now.get("email") or "").strip().lower()
    if any((u.get("email") or "").lower() == email for u in users) or (users and not email):
        say(f"   user: ok ({', '.join(u.get('name') or u.get('email') or '' for u in users)})")
    elif not (email and rep_now.get("firstName") and rep_now.get("lastName")):
        say("   user: NONE and no representative name/e-mail in the profile — add by hand (pp_add_user.py)")
    else:
        like = next((u for u in a.users(USER_LIKE_LOC) if (u.get("roles") or {}).get("role") == "admin"), None)
        say(f"   user: create {rep_now['firstName']} {rep_now['lastName']} <{email}> (admin)" + (" ✓" if apply else ""))
        if apply and like:
            model = a.call("GET", SERVICES, f"/users/{like['id']}")
            res = a.call("POST", SERVICES, "/users/", body={
                "companyId": full["companyId"], "firstName": rep_now["firstName"], "lastName": rep_now["lastName"],
                "email": email, "phone": rep_now.get("phoneNumber") or "", "type": "account", "role": "admin",
                "locationIds": [lid], "permissions": model.get("permissions") or {}})
            say(f"     created {(res.get('user') or res).get('id')} — first login: Forgot password at app.poolprofits.com")

    # 3. phone: three numbers (SOP) named by line + forwarding to the business phone
    try:
        tw = pp_a2p.twilio(a, lid)
    except Exception:  # noqa: BLE001
        tw = None
    target = e164(full.get("phone") or "") or e164((o or {}).get("phone") or "")
    nums: list[str] = []
    main = ""
    if tw is None:
        say("   phone: LC Phone NOT active (Pedro: Settings → Phone Numbers → activate)")
    else:
        names = dict(tw.get("numberName") or {})
        nums = list(names.keys())
        picks: list[dict] = []
        kyc = a.get(BACKEND, "/phone-system/kyc-verification/status", {"entityId": lid, "entity": "LOCATION"})
        if not nums and kyc.get("status") != "completed":
            say("   phone: no number; first purchase needs GHL identity check (Persona) — Frank buys the FIRST one once "
                f"in Settings → Phone Numbers (area code {target[2:5] or '?'}); I buy the other two")
        elif len(nums) < LINE_CAP.get(lid, len(LINES)):
            avail = a.get(BACKEND, f"/phone-system/numbers/location/{lid}/available",
                          {"countryCode": "US", "firstPart": target[2:5], "smsEnabled": "true", "voiceEnabled": "true",
                           "mmsEnabled": "true", "numberTypes": "local"})
            city = (full.get("city") or "").lower()
            pool = sorted(avail.get("numbers", []), key=lambda n: (n.get("locality") or "").lower() != city)
            need = LINE_CAP.get(lid, len(LINES)) - len(nums)
            picks = pool[:need]
            if not picks:
                say(f"   phone: no {target[2:5]} numbers available")
            for pick in picks:
                if apply and BUY:
                    a.call("POST", BACKEND, f"/phone-system/numbers/location/{lid}/purchase", body={
                        "addressSid": "", "bundleSid": "", "countryCode": "US", "numberType": "local",
                        "phoneNumber": pick["phoneNumber"], "stripeAccountId": "", "locality": pick.get("locality", ""),
                        "region": pick.get("region", ""), "paymentIntentId": "", "paymentMethodId": "",
                        "fingerprintId": avail.get("fingerprintId"), "skipLocationKYC": False})
                    nums.append(pick["phoneNumber"])
                say(f"   phone: {'bought' if apply and BUY else 'would buy (team buys; --buy only if someone asked Pedro)'} {pick['phoneNumber']} ({pick.get('locality')})")
            if apply and BUY and picks:
                time.sleep(5)
                tw = pp_a2p.twilio(a, lid)
                names = dict(tw.get("numberName") or {})
        # line names: Website & GBP (main, the A2P verification number) / Google Ads / Facebook Ads
        # only in an account nobody named yet, or numbers I just bought: an older account with its own names (Poolheads:
        # "Google Adwords", main line unnamed) must not get its old lines relabelled (10/11).
        free = [l for l in LINES if l not in names.values()]
        fresh = not any((v or "").strip() for v in names.values())
        bought = {p["phoneNumber"] for p in picks}
        for n in nums:
            if not (names.get(n) or "").strip() and free and (fresh or n in bought):
                line = free.pop(0)
                say(f"   phone: name {n} → {line}" + (" ✓" if apply else ""))
                if apply:
                    a.call("POST", BACKEND, f"/phone-system/twilio-accounts?locationId={lid}", body={"number": n, "friendlyName": line})
                    names[n] = line
        fwd = tw.get("forwardingNumbers") or {}
        try:
            ring = {n["phoneNumber"] for n in a.get(BACKEND, f"/phone-system/numbers/location/{lid}").get("numbers", [])
                    if n.get("linkedRingAllUsers")}
        except Exception:  # noqa: BLE001  (404 when the sub-account has no number yet)
            ring = set()
        todo = [n for n in nums if not fwd.get(n) and not (tw.get("inboundCallService") or {}).get(n) and n not in ring]
        if todo and target:
            say(f"   forwarding {', '.join(todo)} → {target}" + (" ✓" if apply else ""))
            if apply:
                for n in todo:
                    a.call("POST", BACKEND, f"/phone-system/twilio-accounts?locationId={lid}",
                           body={"number": n, "forwardingNumber": target})
        elif nums:
            say(f"   phone: {len(nums)} number(s), forwarding ok")
        main = next((n for n, l in names.items() if l == LINES[0]), nums[0] if nums else "")

    # 4. SOP custom values (Fase 1) + A2P site (Fase 2) + campaign (Fases 4–6)
    cvs = {c["name"].lower(): c for c in a.custom_values(lid)}
    def setcv(name: str, value: str) -> None:
        c = cvs.get(name.lower())
        if apply:
            if c:
                a.call("PUT", SERVICES, f"/locations/{lid}/customValues/{c['id']}", body={"name": c["name"], "value": value})
            else:
                a.call("POST", SERVICES, f"/locations/{lid}/customValues", body={"name": name, "value": value})
    cv = lambda n: ((cvs.get(n.lower()) or {}).get("value") or "").strip()  # noqa: E731
    a2p_num = re.sub(r"\D", "", cv("A2P Verification Number"))[-10:]
    if main and a2p_num not in {n[-10:] for n in nums}:  # empty or provisional (business phone): use the main GHL number
        say(f"   custom value A2P Verification Number → {main} (main number)" + (" ✓" if apply else ""))
        setcv("A2P Verification Number", f"({main[2:5]}) {main[5:8]}-{main[8:]}")
    biz_logo = (full.get("business") or {}).get("logoUrl") or full.get("logoUrl") or ""
    if not cv("Logo URL").startswith("http") and biz_logo.startswith("http") and live(biz_logo):
        say("   custom value Logo URL ← Business Profile logo" + (" ✓" if apply else ""))
        setcv("Logo URL", biz_logo)
        if apply:
            cvs["logo url"] = {**(cvs.get("logo url") or {}), "value": biz_logo}
    cv_missing = [n for n in ("Business Address", "Business Email", "Friendly Business Name", "Legal Business Name", "Logo URL")
                  if not cv(n) or cv(n).lower() in ("none", "null")]
    if cv("Logo URL").startswith("http") and not live(cv("Logo URL")):
        cv_missing.append("Logo URL (doesn't open publicly)")
    if cv_missing:
        say(f"   custom values missing (SOP): {', '.join(cv_missing)}")
    site, dom = a2p_site(a, lid)
    # /contact-us form: the snapshot leaves formId "none" ("Unable to find form" → A2P opt-in check fails, Cleverblu
    # 24/11) → the account's "Landing Page - Optin Form"; skipped when it is already a form of this account
    try:
        for line in pp_a2p_contact_form.fix(a, lid, full["name"], apply):
            if "form ok" not in line:
                say(f"   {line}")
    except Exception as e:  # noqa: BLE001
        say(f"   A2P /contact-us form: ERROR {str(e)[:200]}")
    # the snapshot's privacy step was "/privacy-policy-440453" → 404 on /privacy-policy (Cleverblu 23/11, South OC 21/12)
    if site:
        for f in a.get(SERVICES, "/funnels/funnel/list", {"locationId": lid}).get("funnels", []):
            for st in f.get("steps", []) if "a2p" in (f.get("name") or "").lower() else []:
                if re.fullmatch(r"/privacy-policy-\d+", st.get("url") or ""):
                    say(f"   A2P site: privacy step {st['url']} → /privacy-policy" + (" ✓" if apply else ""))
                    if apply:
                        cur = a.call("GET", BACKEND, f"/funnels/funnel/{f['_id']}/step/{st['id']}")["data"]
                        pp_a2p.backup(slugify(full["name"]), f"a2p-step-{st['id']}.json", cur)
                        a.call("PUT", BACKEND, f"/funnels/funnel/step/{f['_id']}", body={
                            **cur, "sequence": str(cur["sequence"]), "stepId": st["id"], "url": "/privacy-policy",
                            "locationId": lid, "funnelId": f["_id"]})
                        time.sleep(30)  # the live domain picks the new path up in under a minute
    site_live = bool(site) and all(live(f"{site}/{p}") for p in ("privacy-policy", "terms-of-use", "contact-us"))
    review: dict = {}
    if not site:
        say(f"   A2P site: no domain on the A2P website yet ({dom or 'no domain at all'}) — Frank connects go.<domain>, "
            "client points CNAME go → sites.ludicrous.cloud")
    elif not site_live:
        say(f"   A2P site: {site} not loading yet (DNS/SSL pending)")
    else:
        for name, path in (("Privacy Policy", "privacy-policy"), ("Terms of Use", "terms-of-use")):
            if cv(name) != f"{site}/{path}":
                say(f"   custom value {name} → {site}/{path}" + (" ✓" if apply else ""))
                setcv(name, f"{site}/{path}")
        if (full.get("website") or "").rstrip("/").lower() != site:
            say(f"   brand website → {site} (as Southern)" + (" ✓" if apply else ""))
            if apply:
                try:
                    a.call("PUT", SERVICES, f"/locations/{lid}", body={"website": site, "business": {**(full.get("business") or {}), "website": site}})
                except Exception as e:  # some locations answer 422 "property business should not exist" (West Coast 12/11)
                    if "property business should not exist" not in str(e):
                        raise
                    a.call("PUT", SERVICES, f"/locations/{lid}", body={"website": site})
        if tw is not None:
            cur = tw.get("campaignDetails") or {}
            want = pp_a2p.build_campaign(a, a.location(lid), site)
            stale = {k for k in ("useCaseDescription", "privacyPolicyUrl", "termsAndConditionsUrl", "optInImageUrl", "endUserConsent")
                     if cur.get(k) != want[k]} or cur.get("sampleMessages") != want["sampleMessages"]
            if stale and not (tw.get("compliance") or {}).get("standardRegistration", {}).get("brandSid"):
                say("   A2P campaign details: SOP texts + links" + (" ✓" if apply else ""))
                if apply:
                    pp_a2p.backup(slugify(full["name"]), "twilio-accounts.json", tw)
                    a.call("PUT", BACKEND, f"/phone-system/twilio-accounts?locationId={lid}", body={"campaignDetails": want})

    # 5. status / AI compliance review / submit
    if tw is not None:
        st = pp_a2p.status_row(a, {"id": lid, "name": full["name"]})
        ready = site_live and st["numbers"] and not st["profile_missing"] and st["campaign_details"] and not cv_missing
        if st["brand"] or st["campaign"]:
            say(f"   A2P: brand {st['brand'] or '—'}, campaign {st['campaign'] or '—'}")
        elif ready and submit and apply and lid not in IRS_OK:
            say("   A2P: READY, waiting on the IRS letter → pp_a2p_auto.py letter, then pp_a2p_auto.py run submits it")
        elif ready and submit and apply:
            review = pp_a2p.compliance_review(a, lid, site)
            if not review.get("isCompliant"):
                bad = [c.get("label") for c in review.get("checks", []) if not c.get("passed")] + review.get("errors", [])
                say(f"   A2P: AI compliance review FAILED ({review.get('passedChecks')}/{review.get('totalChecks')}): {bad} — not submitted")
            else:
                tw = pp_a2p.twilio(a, lid)
                cd = {**(tw.get("campaignDetails") or {}), "optInValidationId": review.get("optInValidationId", "")}
                a.call("PUT", BACKEND, f"/phone-system/twilio-accounts?locationId={lid}", body={"campaignDetails": cd})
                pp_a2p.backup(slugify(full["name"]), "twilio-accounts-before-submit.json", pp_a2p.twilio(a, lid))
                r = a.call("POST", pp_a2p.ISV, f"/compliance/{full['companyId']}/standard-registration/{lid}?brandType=standard")
                say(f"   A2P: AI review {review.get('passedChecks')}/{review.get('totalChecks')} ✓ → SUBMITTED {json.dumps(r)[:200]}")
        else:
            missing = [x for x, ok in (("live site", site_live), ("number", st["numbers"]),
                                       ("profile " + ",".join(st["profile_missing"]), not st["profile_missing"]),
                                       ("custom values " + ",".join(cv_missing), not cv_missing),
                                       ("campaign details", st["campaign_details"])) if not ok]
            say("   A2P: " + ("READY to submit" if ready else "waiting on " + "; ".join(missing)))
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-n", "--name", action="append", default=[])
    p.add_argument("--scan", action="store_true", help="sub-accounts created in the last 30 days")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--submit", action="store_true")
    p.add_argument("--buy", action="store_true", help="really buy missing numbers (Pedro 28/12: only on request)")
    args = p.parse_args()
    global BUY
    BUY = args.buy
    a = Agency()
    locs = a.locations()
    if args.scan:
        since = (dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(days=30)).isoformat()
        todo = [l for l in locs if (l.get("dateAdded") or "") >= since]
    else:
        todo = [match_location(locs, n) or sys.exit(f"not found: {n}") for n in args.name]
    for loc in sorted(todo, key=lambda l: l.get("dateAdded") or ""):
        try:
            print("\n".join(process(a, loc, args.apply, args.submit)))
        except Exception as e:  # noqa: BLE001
            print(f"== {loc.get('name')}: ERROR {str(e)[:300]}")


if __name__ == "__main__":
    main()
