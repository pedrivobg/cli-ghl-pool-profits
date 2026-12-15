#!/usr/bin/env python3
"""Poolheads: go.poolheadscare.com home page → leak detection & repair only (ClickUp 1k5hqkfg62x).

    python3 scripts/ph_lp_leak.py plan      # before → after of every text (nothing is written)
    python3 scripts/ph_lp_leak.py apply     # backup + live save + re-read check

poolheadscare.com now sells only pool/spa leak detection and repair (North Houston). The CRM site's home page
(funnel "New A2P Verification" v8yFVtSbJzTeAlzf3K92, step /home, page CSYnGDK3xpSDS1CLsIBo, served at the root of
go.poolheadscare.com) still sold weekly service / chemical balancing / green pool cleanup / "500+ pools" with the
template testimonials (Albert Flores, Kristin Watson, Cody Fisher).

Only copy changes: headings, paragraphs, button labels, FAQ, testimonials (real Google reviews shown on
poolheadscare.com, verbatim excerpts), page meta. Non-text changes, both small fixes:
  - the 3 stock-photo avatars of the template testimonials are hidden (they are not the real reviewers);
  - button-uOmAzsWQMF had a broken click-to-call number (label text pasted into phoneNumber) → the custom value.
Form (Landing Page - Optin Form), layout, images, tracking, nav and footer links stay as they are.
Every old value is checked against the live page first: any drift → nothing is written.
Save: POST backend /funnels/builder/autosave/{pageId} with pageType "live" (+ meta via /funnels/funnel/funnel-page).
"""
from __future__ import annotations

import copy
import json
import sys
import time

import requests

from _common import ROOT, load_dotenv

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

LOC = "PeUynYCMm8e6PJMy785O"
PAGE = "CSYnGDK3xpSDS1CLsIBo"
FUNNEL = "v8yFVtSbJzTeAlzf3K92"
BDIR = ROOT / "backup" / "poolheads"
PHONE_CV = "{{custom_values.a2p_verification_number}}"

# element id → (old extra.text.value, new)
TEXT = {
    # hero
    "heading-Zc6xlc65jr": ("<h1>Weekly Pool Service. Book Your Free Pool Inspection Today.</h1>",
                           "<h1>Pool Leak Detection &amp; Repair in North Houston. We Find It. We Fix It.</h1>"),
    "paragraph-oGrS4vFxJu": (
        "<p>Our licensed technicians are trained experts with years of experience and proven results in pool care for "
        "{{custom_values.service_area}}.</p>",
        "<p>Losing water? Our licensed and insured team uses dye, audio and pressure testing to pinpoint pool and spa "
        "leaks in The Woodlands, Magnolia, Tomball, Spring, Montgomery and Conroe.</p>"),
    "button-U3hrSMF9vu": ("Book Your Free Inspection", "Schedule Leak Detection"),
    # services
    "paragraph-tj4BH7KDug": ("<p>500+ Pools Serviced in {{custom_values.service_area}}</p>",
                             "<p>5.0 on Google · 52 Reviews</p>"),
    "heading-jcFDeviCcx": ("<h1>Services for Every Pool</h1>", "<h1>Leak Detection &amp; Repair Services</h1>"),
    "paragraph-DQgkni2SIK": (
        "<p>Discover our specialized pool care programs designed for every home and budget — from weekly maintenance "
        "to one-time cleanups and repairs.</p>",
        "<p>We find where the water is going, explain what we find in a written report and quote the repair before "
        "any work starts.</p>"),
    "heading-52C7ijBSZW": ("<h1>Green Pool Cleanup</h1>", "<h1>Pool &amp; Spa Leak Detection</h1>"),
    "heading-9JgeUaPgWa": ("<h1>Chemical Balancing</h1>", "<h1>Plumbing Pressure Testing</h1>"),
    "heading-UstoV67Vxp": ("<h1>Weekly Pool Service</h1>", "<h1>Pool Leak Repair</h1>"),
    # why choose
    "heading-_rL0OMM78f": ("<h1>Why Choose {{custom_values.legal_business_name}}</h1>",
                           "<h1>Why North Houston Pool Owners Choose Poolheads</h1>"),
    "paragraph-VeHZtMbxUN": (
        "<p>We go beyond cleaning — we help you enjoy a pool you never have to worry about, all year round.</p>",
        "<p>When water is disappearing, you want someone who finds the real cause instead of guessing.</p>"),
    "heading-5PG3V3JbmD": ("<h1>Plans That Fit Your Pool</h1>", "<h1>Leak Specialists</h1>"),
    "paragraph-pPo1FKVNya": (
        "<p>From weekly maintenance to green pool cleanup, we tailor service to what matters most to you</p>",
        "<p>Leak detection is the work we're known for, from skimmers and light niches to lines under the deck.</p>"),
    "heading-jarR8pc3Hr": ("<h1>Reliable Service</h1>", "<h1>Test Before We Dig</h1>"),
    "paragraph-2RSfHxQUBy": (
        "<p>Clean, professional service that's designed to keep you and your family safe and comfortable</p>",
        "<p>Testing points us to the leak, so we only dig where the repair is.</p>"),
    "heading-9X5_MJJV9Q": ("<h1>Licensed Technicians</h1>", "<h1>100% Employees</h1>"),
    "paragraph-v9FJhlHoRg": (
        "<p>Every visit is handled by trained, certified pool professionals you can trust.</p>",
        "<p>No subcontractors. Every technician is on our payroll, licensed and insured.</p>"),
    # about
    "heading-5KtXueuRZU": ("<h1>More Than Pool Cleaning. We Protect Your Investment</h1>",
                           "<h1>Locally Owned Leak Detection &amp; Repair Team in Magnolia, TX</h1>"),
    "paragraph-lBm57FXehY": (
        "<p>Pool care is more than a chemical check — it's a way to protect your home, physically and financially. "
        "We believe every pool owner deserves crystal-clear water without the hassle. Led by licensed technicians, "
        "{{custom_values.legal_business_name}} offers reliable service where homeowners in "
        "{{custom_values.service_area}} can trust every visit. Whether you need routine maintenance, repairs, or a "
        "one-time cleanup, our mission is to give you a pool you never have to think twice about.</p>",
        "<p>Poolheads opened in 2020 and still runs out of Magnolia. We're not a franchise, and everyone on our crew "
        "is on our payroll: no subcontractors, ever. We test the pool and spa, explain where the water is going in a "
        "written report and quote the repair before any work starts. Leak detection comes with a 6-month warranty "
        "when all recommended repairs are completed.</p>"),
    "button-l3eg3iOajJ": ("Book Your Free Inspection", "Schedule Leak Detection"),
    # form section
    "heading-Jf_DpIUlb7": ("<h1>Ready to Try Our Pool Service Risk-Free?</h1>", "<h1>Is Your Pool Losing Water?</h1>"),
    "paragraph-7q2euBkxDC": (
        "<p>No experience needed. No pressure. Just you, our team, and a chance to experience the difference "
        "professional pool care makes.</p>",
        "<p>Tell us what's going on with your pool, and we'll call or text you back. Homeowners and pool companies "
        "welcome.</p>"),
    # testimonials: real Google reviews shown on poolheadscare.com (verbatim excerpts)
    "heading-nN9Ze-Bn3y": ("<h1>What Our Customers Are Saying</h1>", "<h1>What Our Customers Say on Google</h1>"),
    "paragraph-rvonO42l7w": ("<p>Real stories. Real results. Hear from homeowners who trust us with their pool.</p>",
                             "<p>5.0 on Google · 52 reviews from North Houston pool owners.</p>"),
    "heading-Ae0jn7ZMq2": ("<h5><strong>Albert Flores</strong></h5>", "<h5><strong>Michael Hostetler</strong></h5>"),
    "paragraph-k-4g4M-uYt": (
        "<p>The techs here are legit — professional and reliable. I came for the maintenance, stayed for the peace "
        "of mind.</p>",
        "<p>Had a leak that was very hard to find. Felipe and George were very persistent and finally found it. "
        "These guys were very professional and explained the repair and what they were doing along the way. Prices "
        "were very reasonable.</p>"),
    "heading-y-mCK-FceH": ("<h5><strong>Kristin Watson</strong></h5>", "<h5><strong>Rich Kern</strong></h5>"),
    "paragraph--nN_IevFZY": (
        "<p>I joined their weekly service and haven't touched a pool chemical since. My water's always crystal "
        "clear.</p>",
        "<p>The guys at POOLHEADS deserve a review because of their incredible knowledge, customer service, ethics, "
        "costs and timeley response. They are patient and answered all my questions.</p>"),
    "heading-ToJxUkBeLl": ("<h5><strong>Cody Fisher</strong></h5>", "<h5><strong>Jaime Dominguez</strong></h5>"),
    "paragraph-IF_YmDwYqm": (
        "<p>Before hiring them, I was constantly fighting cloudy water and algae. After a few weeks, my pool looked "
        "better than ever — one less thing to worry about.</p>",
        "<p>Great service showed up as promised. Plus great communication from the owner.</p>"),
    "button-uOmAzsWQMF": ("Book Your Free Inspection", "Schedule Leak Detection"),
    # final CTA
    "heading-UhSNxl2MnR": ("<h1>Claim Your Free Pool Inspection Today</h1>", "<h1>Let's Find the Leak and Fix It</h1>"),
    "paragraph-ty8Vt7djCo": (
        "<p>Join hundreds of homeowners discovering the benefits of professional pool care — no stress, no "
        "surprises. No experience needed. Just book your spot and let us handle the rest.</p>",
        "<p>Book an inspection for your own pool or refer a customer's leak. We'll test for the source of water "
        "loss, explain what we find and quote the repair.</p>"),
    "button-gSnvs6I2U2": ("Book Your Free Inspection", "Schedule Leak Detection"),
    # footer
    "paragraph-kV2RlbGpua": (
        "<p>Licensed pool care focused on clean water, reliability, and peace of mind.</p>",
        "<p>Pool and spa leak detection and repair for North Houston homeowners and pool companies. Locally owned in "
        "Magnolia. Licensed &amp; insured.</p>"),
}

# FAQ (faq-GCa3IlL7AK): 5 items → 5 items from poolheadscare.com's FAQ
FAQ_ID = "faq-GCa3IlL7AK"
FAQ_OLD_HEADINGS = [
    "<h4>Do I need to be home during service</h4>",
    "<h4>What's included in weekly maintenance?</h4>",
    "<h4>Is pool service safe for kids and pets?</h4>",
    "<h4>How much does weekly service cost?</h4>",
    "<h4>Can I switch plans or cancel anytime?</h4>",
]
FAQ_NEW = [
    ("How can I tell if my pool is leaking or just evaporating?",
     "Run a 24-hour bucket test. Set a bucket of pool water on a step, mark both water levels and compare them a day "
     "later. If the pool drops more than the bucket, you likely have a leak. About 1/4 inch a day is typical "
     "evaporation in North Houston."),
    ("How much does pool leak detection cost?",
     "It depends on what needs testing, such as plumbing lines, an attached spa or water features. We provide a quote "
     "before testing. You'll get a written report, and we make a temporary repair when possible."),
    ("What does a pool leak inspection include?",
     "We inspect the pool and equipment pad and use dye, pressure or acoustic testing based on the suspected leak. "
     "You get a written report with the findings and repair options."),
    ("Will you need to drain my pool for testing?",
     "Our testing usually takes place with the pool filled. We use the water level and the results of dye, pressure "
     "and acoustic tests to narrow down the source."),
    ("What areas do you serve?",
     "North Houston is our primary service area, including The Woodlands, Spring, Conroe, Magnolia, Tomball and "
     "Montgomery. Our extended service area includes Katy and other parts of Greater Houston. Send us your ZIP code "
     "to confirm availability."),
]

# Template stock-photo avatars next to the testimonials: hidden (not the real reviewers).
HIDE = ["image-KycFjKmLaH", "image-dPJuawVLLA", "image-ii9vDaKWww"]
# Broken click-to-call number (the builder's label text was pasted into the field).
PHONE_FIX = {"button-uOmAzsWQMF": PHONE_CV}
# Alt text of the menu icon (template leftover).
ALT = {"nav-menu-qo6ywFO0C7": ("Affiliate content creators", "Menu")}

META = {"title": "Pool Leak Detection & Repair in North Houston, TX | Poolheads",
        "description": "Poolheads finds and repairs pool and spa leaks in The Woodlands, Magnolia, Tomball, Spring, "
                       "Montgomery and Conroe. Dye, audio and pressure testing. Call (936) 314-9255."}


def nodes(data: dict):
    def walk(node):
        if isinstance(node, dict):
            if "extra" in node and node.get("id"):
                yield node["id"], node
            for key in ("elements", "children"):
                for child in node.get(key) or []:
                    yield from walk(child)
        elif isinstance(node, list):
            for child in node:
                yield from walk(child)
    for s in data.get("sections") or []:
        yield from walk(s.get("elements") or [])


def transform(data: dict) -> tuple[dict, list[tuple[str, str, str]], list[str]]:
    """→ (new data, [(id, before, after)], problems). Problems = live value differs from the expected old one."""
    new = copy.deepcopy(data)
    diff, bad = [], []
    seen = set()
    for nid, node in nodes(new):
        ex = node["extra"]
        if nid in TEXT:
            seen.add(nid)
            old, want = TEXT[nid]
            cur = (ex.get("text") or {}).get("value")
            if cur == want:
                continue
            if cur != old:
                bad.append(f"{nid}: texto atual {cur!r} != esperado")
                continue
            ex["text"]["value"] = want
            diff.append((nid, old, want))
        if nid == FAQ_ID:
            seen.add(nid)
            items = ex["faqList"]["value"]
            heads = [i["heading"] for i in items]
            if heads == [f"<h4>{q}</h4>" for q, _ in FAQ_NEW]:
                continue
            if heads != FAQ_OLD_HEADINGS:
                bad.append(f"{nid}: perguntas atuais {heads}")
                continue
            for item, (q, a) in zip(items, FAQ_NEW):
                diff.append((f"{nid}#{item['id']}", f"{item['heading']} {item['text']}", f"<h4>{q}</h4> <p>{a}</p>"))
                item["heading"], item["text"] = f"<h4>{q}</h4>", f"<p>{a}</p>"
        if nid in HIDE:
            seen.add(nid)
            vis = ex.setdefault("visibility", {"value": {}})["value"]
            if not (vis.get("hideDesktop") and vis.get("hideMobile")):
                vis.update({"hideDesktop": True, "hideMobile": True})
                diff.append((nid, "visível (avatar de banco de imagens do template)", "oculto"))
        if nid in PHONE_FIX:
            seen.add(nid)
            cur = (ex.get("phoneNumber") or {}).get("value")
            if cur != PHONE_FIX[nid]:
                ex["phoneNumber"]["value"] = PHONE_FIX[nid]
                diff.append((f"{nid} phoneNumber", cur, PHONE_FIX[nid]))
        if nid in ALT:
            seen.add(nid)
            old, want = ALT[nid]
            ip = (ex.get("imageProperties") or {}).get("value") or {}
            if ip.get("altText") == old:
                ip["altText"] = want
                diff.append((f"{nid} alt", old, want))
    missing = (set(TEXT) | {FAQ_ID} | set(HIDE) | set(PHONE_FIX) | set(ALT)) - seen
    bad += [f"{m}: elemento não encontrado" for m in sorted(missing)]
    return new, diff, bad


def read(a: Agency) -> tuple[dict, dict]:
    page = a.get(BACKEND, f"/funnels/page/{PAGE}")
    assert page["locationId"] == LOC and page["funnelId"] == FUNNEL, (page["locationId"], page["funnelId"])
    return page, requests.get(page["pageDataDownloadUrl"], timeout=60).json()


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "plan"
    if mode not in ("plan", "apply"):
        print(__doc__)
        return 2
    load_dotenv()
    a = Agency()
    page, data = read(a)
    new, diff, bad = transform(data)
    meta = {**(page.get("meta") or {}), **META}
    meta_diff = [(k, (page.get("meta") or {}).get(k), v) for k, v in META.items() if (page.get("meta") or {}).get(k) != v]
    print(f"page {PAGE} ({page.get('name')}) funnel {FUNNEL} — go.poolheadscare.com/  pageVersion {page.get('pageVersion')}")
    for nid, before, after in diff:
        print(f"\n[{nid}]\n  - {before}\n  + {after}")
    for k, before, after in meta_diff:
        print(f"\n[meta.{k}]\n  - {before!r}\n  + {after!r}")
    print(f"\n{len(diff)} mudanças no corpo, {len(meta_diff)} na meta")
    for b in bad:
        print("✗", b)
    if bad:
        print("página mudou desde o plano: nada gravado")
        return 1
    if mode == "plan" or not (diff or meta_diff):
        return 0

    BDIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    (BDIR / f"lp-{PAGE}-{stamp}.json").write_text(json.dumps({"page": page, "pageData": data}, ensure_ascii=False))
    print(f"backup: backup/poolheads/lp-{PAGE}-{stamp}.json")
    history = page.get("versionHistory") or [{}]
    a.call("POST", BACKEND, f"/funnels/builder/autosave/{PAGE}",
           body={"funnelId": FUNNEL, "pageData": new, "pageVersion": page.get("pageVersion") or 1,
                 "pageType": "live", "manualSave": True, "meta": meta,
                 "integrations": history[0].get("integrations") or {}})
    a.call("POST", BACKEND, f"/funnels/funnel/funnel-page/{PAGE}", body={"meta": meta})
    for _ in range(8):  # reads lag behind writes
        time.sleep(4)
        after_page, saved = read(a)
        _, redo, bad = transform(saved)
        if not redo and not bad and after_page["meta"].get("title") == META["title"]:
            break
    form_ok = json.dumps(saved).count('"oz7TXXdom7c5r49emChQ"') == json.dumps(data).count('"oz7TXXdom7c5r49emChQ"')
    ok = not redo and not bad and after_page["meta"].get("title") == META["title"] and form_ok
    print(f"{'✓' if ok else '✗ VERIFICAR'} salvo (title {after_page['meta'].get('title')!r}, form intacto: {form_ok})")
    for nid, before, _ in redo:
        print("   ainda antigo:", nid, before[:80])
    for b in bad:
        print("   ✗", b)
    print("conferir ao vivo em ~1 min: curl -s https://go.poolheadscare.com/ | grep -c -i 'weekly'  (esperado 0)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
