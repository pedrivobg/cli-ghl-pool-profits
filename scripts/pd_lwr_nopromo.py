#!/usr/bin/env python3
"""Pool Duck Lakewood Ranch: Google + FB ad landing pages without the "free month" offer (Ed/Val 18/12).

    GHL_AGENCY=poolduck python3 scripts/pd_lwr_nopromo.py            # plan (nothing written)
    GHL_AGENCY=poolduck python3 scripts/pd_lwr_nopromo.py --apply    # backup + live save + re-read check

Ed 17/12: LWR does not want the free month in ads/print/site/CRM. Val 18/12 (thread 1a286818af4d71f3) gave the copy:
hero "Spend Your Weekends in the Pool, Not Cleaning It" + weekly service line, "what happens next" line by the form,
button "Get My Free Quote" (= the submit button of the 2 LWR ad forms), services Connie confirmed below the form
(no acid washes / draining / construction / remodeling / leak detection). Reviews stay hidden (the old one was
Wesley Chapel's) until we have real Lakewood Ranch ones. Every old value is checked first: drift → nothing written.
Same save mechanics as pd_lwr_pages.py (autosave pageType "live" + funnel-page meta).
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import requests

from _common import ROOT, keep_redirect, load_dotenv
from bv_service_forms import latest_form_data
from pd_lwr_pages import nodes

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

LWR = "MosKIX4oux96vchwHZ5W"
PAGES = {"YFcLwNp6AYdOUnJeXcWE": "Google landing", "cnsiCLgYk8DdEzZhRhwE": "FB landing"}
FORMS = {"L35gq3SnSDyoda4Kl9D4": "Google AdWords", "331LWSK5w0JSbZFswx4q": "Facebook Leads"}
BUTTON = "Get My Free Quote"
TEXT = {
    "heading-HhXWVsaZI8": (
        "<h1><strong>YOU <u>LOVE US</u> YOUR 3RD MonTH IS FREE!</strong></h1><h1></h1><h1><strong>YOU <u>HATE US</u> "
        "YOUR 1ST MONTH IS FREE!</strong></h1>",
        "<h1><strong>Spend Your Weekends in the Pool, Not Cleaning It</strong></h1>"),
    "sub-heading-eyigoibV2r": (
        "<h2><em>* New Customers Only </em>*</h2>",
        "<h2>Our friendly, certified pool pros handle the weekly cleaning, water testing and balancing, and routine "
        "equipment checks, so you can just enjoy your pool.</h2>"),
    "sub-heading-A-7w6uJdz8": (
        "<h2><strong>SATISFACTION GUARANTEE PROMO ON YOUR POOL CLEANING </strong></h2><h2><em>(Fill Out This Form To "
        "Lock In Your Discount!)</em></h2>",
        "<h2><strong>Tell us a little about your pool and we'll help you find the right weekly service.</strong></h2>"),
    "sub-heading-SHeqFcylUq": (
        "<h2><em>* PROMO APPLIES TO NEW CLIENTS ONLY </em>*</h2>",
        "<h2><em>Get your free quote today</em></h2>"),
    # popup (popupsList: the popup the live page opens; pd_lwr_pages.nodes() does not walk it)
    "heading--yma7fnAyp": ("<h1>Claim Your Promo Pricing</h1>", "<h1>Get Your Free Quote</h1>"),
    "heading-7t7cbX90KL": (
        "<h1>You love us; the 3rd month is FREE. You hate us, your 1st month is FREE.</h1>",
        "<h1>Tell us a little about your pool and we'll help you find the right weekly service.</h1>"),
    "sub-heading-HKWgsNA9DH": ("<h2><em>SUMMER PROMO:</em></h2>", "<h2><em>FREE QUOTE</em></h2>"),  # also hidden
    "paragraph-Xx11aOzC-d": (
        "<p>Over 15+ years of pool service experience!</p><p></p><p>Pool Duck is a family-owned locally ran business "
        "with over 30 years of experience in the field. We are career-trained service and repair professionals who "
        "love and take pride in what we do and are dedicated to the families we serve. Our goal is to set a new "
        "standard in the pool service industry and to provide you with the most professional pool care in all of "
        "Lakewood Ranch.</p><p><br>We are here to be your one-stop shop for all your backyard needs. Not only do we "
        "provide weekly service, but we do everything from full new equipment install and automation, to tile repair "
        "and acid washes. If we don’t do it, we know someone reputable who can.</p>",
        "<p>Over 15+ years of pool service experience!</p><p></p><p>Pool Duck is a family-owned locally ran business "
        "with over 30 years of experience in the field. We are career-trained service and repair professionals who "
        "love and take pride in what we do and are dedicated to the families we serve. Our goal is to set a new "
        "standard in the pool service industry and to provide you with the most professional pool care in all of "
        "Lakewood Ranch.</p><p><br>Besides weekly pool service, we also take care of filter cleaning, filter "
        "cartridge replacement, green-to-clean service and pool chemical startups.</p>"),
}
HIDE = {"sub-heading-HKWgsNA9DH", "sub-heading-SHeqFcylUq"}  # "SUMMER PROMO:", popup subline (repeats the title)
META_OLD = "Secure your promo rate today!"
META_NEW = "Get your free quote today!"


def edit(data: dict) -> tuple[dict, list[str], list[str]]:
    notes, drift = [], []
    found = set()
    popup_list = [(e["id"], e) for p in data.get("popupsList") or [] for e in p.get("elements") or [] if e.get("id")]
    for nid, node in [*nodes(data), *popup_list]:
        ex = node.get("extra") or {}
        if nid in TEXT:
            found.add(nid)
            old, new = TEXT[nid]
            cur = ex["text"]["value"]
            if cur not in (old, new):
                drift.append(f"{nid}: {cur[:80]!r}")
            elif cur == old:
                ex["text"]["value"] = new
                notes.append(f"{nid}: {old[:50]!r} → {new[:60]!r}")
        if nid in HIDE:
            found.add(nid)
            vis = ex.setdefault("visibility", {"value": {}})["value"]
            if not (vis.get("hideDesktop") and vis.get("hideMobile")):
                vis.update({"hideDesktop": True, "hideMobile": True})
                notes.append(f"oculto {nid}")
    missing = (set(TEXT) | HIDE) - found
    drift += [f"{m}: não achado" for m in missing]
    return data, notes, drift


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    bdir = ROOT / "backup" / "pool-duck-lakewood-ranch"
    bdir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bad = 0
    for pid, label in PAGES.items():
        page = a.get(BACKEND, f"/funnels/page/{pid}")
        assert page["locationId"] == LWR
        data = requests.get(page["pageDataDownloadUrl"], timeout=60).json()
        new, notes, drift = edit(json.loads(json.dumps(data)))
        meta = dict(page.get("meta") or {})
        meta["description"] = (meta.get("description") or "").replace(META_OLD, META_NEW)
        print(f"== {label} ({pid})")
        for n in notes:
            print("   ", n)
        if meta != page.get("meta"):
            print("    meta description →", meta["description"])
        for d in drift:
            print("    DRIFT", d)
        if drift:
            bad += 1
            continue
        if not args.apply or (not notes and meta == page.get("meta")):
            continue
        (bdir / f"page-{pid}-{stamp}.json").write_text(json.dumps({"page": page, "pageData": data}, ensure_ascii=False))
        history = page.get("versionHistory") or [{}]
        a.call("POST", BACKEND, f"/funnels/builder/autosave/{pid}",
               body={"funnelId": page["funnelId"], "pageData": new, "pageVersion": page.get("pageVersion") or 1,
                     "pageType": "live", "manualSave": True, "meta": meta,
                     "integrations": history[0].get("integrations") or {}})
        a.call("POST", BACKEND, f"/funnels/funnel/funnel-page/{pid}", body={"meta": meta})
        ok = False
        for _ in range(6):
            time.sleep(3)
            after = a.get(BACKEND, f"/funnels/page/{pid}")
            saved = requests.get(after["pageDataDownloadUrl"], timeout=60).json()
            _, redo, dr = edit(json.loads(json.dumps(saved)))
            if not redo and not dr:
                ok = True
                break
        bad += not ok
        print(f"    {'✓' if ok else '✗ VERIFICAR'} salvo")
    for fid, name in FORMS.items():
        form, fd = latest_form_data(a, fid)
        assert form["locationId"] == LWR
        btns = [f for f in (fd.get("form") or {}).get("fields", []) if f.get("type") == "submit"]
        cur = [b.get("label") for b in btns]
        print(f"== form {name} ({fid}) botão {cur} → {BUTTON!r}")
        if not btns or all(b.get("label") == BUTTON for b in btns) or not args.apply:
            continue
        (bdir / f"form-{fid}-{stamp}.json").write_text(json.dumps(form, ensure_ascii=False))
        for b in btns:
            b["label"] = BUTTON
        a.call("POST", BACKEND, f"/forms/{fid}", body={"name": form["name"], "formData": keep_redirect(fd)})
        print("    ✓ gravado")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
