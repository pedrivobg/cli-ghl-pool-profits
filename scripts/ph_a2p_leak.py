#!/usr/bin/env python3
"""Poolheads: the "New A2P Verification" site on go.poolheadscare.com → leak detection & repair only (ClickUp 1k5hqkfg62x).

    python3 scripts/ph_a2p_leak.py plan     # before → after (nothing is written)
    python3 scripts/ph_a2p_leak.py apply    # backup + global sections + pages + re-read + live check

Follow-up of ph_lp_leak.py (Home, applied 15/12). Why Home still showed "Cody Fisher… weekly service" and the weekly FAQ:
Main Nav, Testimonials, FAQs and Footer are GLOBAL SECTIONS (`isGlobal: true`). The live render takes them from the
funnel's global-sections file (funnel.globalSectionsUrl, `GET backend /funnels/funnel/fetch/{funnelId}`), not from the
copy inside each page's data. Saving the page changed only that copy. The funnel also has `autoGenerateSchema: true`:
the JSON-LD (LocalBusiness reviews + FAQPage) is rebuilt from the rendered page, so it carried the template reviews too.
Write path (from the page builder's own code): `POST backend /funnels/builder/global-sections/{funnelId}`
`{version: next, sectionData: [sections without sequence/pageId]}` (next = version+1, back to 1 after 4) → the builder
then saves the page. Here: global sections first, then every page, so the copy in each page matches the global one (the builder
re-uploads the page copy as the global one when someone saves a page) and the schema is rebuilt.

Pages: Home CSYnGDK3xpSDS1CLsIBo (only the global copies + resave), /about-us m7mBLYHI9YseYZAZcMaa,
/faqs rRWzI4sH2gyiK83vPeL8, /contact-us CrFgk9ES0n50kQ5BdHcp (only global FAQ + meta). Text only (copy, button labels,
FAQ, meta) plus the Home fixes that live in the global sections (template avatars hidden, broken click-to-call
number, "Affiliate content creators" alt). Forms, consent, legal name, phone custom values and layout are not changed.
/terms-of-use and the Google Ads funnels are not touched. Facts: poolheadscare.com (home, /services/leak-detection/, /about-us/).
Every old value is checked against the live data first: any drift → nothing is written.
"""
from __future__ import annotations

import copy
import json
import re
import sys
import time

import requests

from _common import ROOT, load_dotenv
import ph_lp_leak as home

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

LOC = home.LOC
FUNNEL = home.FUNNEL
BDIR = ROOT / "backup" / "poolheads"
CTA = "Schedule Leak Detection"
FREE = "Book Your Free Inspection"

# ---- global sections (Testimonials, FAQs, Main Nav, Footer): the Home edits that live there ----
G_TEXT = {k: v for k, v in home.TEXT.items() if k in {
    "heading-nN9Ze-Bn3y", "paragraph-rvonO42l7w", "heading-Ae0jn7ZMq2", "paragraph-k-4g4M-uYt", "heading-y-mCK-FceH",
    "paragraph--nN_IevFZY", "heading-ToJxUkBeLl", "paragraph-IF_YmDwYqm", "button-uOmAzsWQMF", "paragraph-kV2RlbGpua"}}
G_FAQ = {home.FAQ_ID: (home.FAQ_OLD_HEADINGS, home.FAQ_NEW, "")}
G_HIDE = list(home.HIDE)
G_PHONE = dict(home.PHONE_FIX)
G_ALT = {"nav-menu-qo6ywFO0C7": ("Affiliate content creators", "Menu"),
         "nav-menu-Vug2_MnPXG": ("Affiliate content creators", "Useful links"),
         "nav-menu-w2TCCrV8yV": ("Affiliate content creators", "Explore site")}
GLOBAL_IDS = {"section-_jeeXkLDhO", "section-34Y-APxdv4", "section-BK1OobeAEu", "section-U8_03is6a_"}

# ---- /about-us ----
ABOUT = "m7mBLYHI9YseYZAZcMaa"
ABOUT_TEXT = {
    "heading-e86rrVF5MZ": ("<h1>More Than Pool Cleaning — We Protect Your Investment</h1>",
                           "<h1>Locally Owned Leak Detection &amp; Repair Team in Magnolia, TX</h1>"),
    "paragraph-PfSiaEwemM": (
        "<p>At {{custom_values.legal_business_name}}, pool care is more than just a chemical check — it's a way to "
        "protect your home, physically and financially. We believe every pool owner deserves crystal-clear water "
        "without the hassle.<br><br>Led by licensed technicians, we offer reliable service where homeowners in "
        "{{custom_values.service_area}} can trust every visit. Whether you're dealing with routine maintenance, "
        "equipment repairs, or a one-time green pool cleanup, our mission is to give you a pool you never have to "
        "think twice about.</p>",
        "<p>At {{custom_values.legal_business_name}}, finding leaks and fixing them is the work we're known for. "
        "Poolheads opened in 2020 and still runs out of Magnolia, right off FM 2978. We're not a franchise, and "
        "everyone on our crew is on our payroll: no subcontractors, ever.<br><br>We test the pool and spa, explain "
        "where the water is going and quote the repair. Homeowners can contact us directly to schedule an "
        "inspection, and pool companies can send us their leak jobs for specialized testing and repair.</p>"),
    "heading-I4v8t7_EcD": ("<h1>Transforming Pools, One Visit at a Time</h1>", "<h1>Find the Real Problem First</h1>"),
    "paragraph-4BvPxerLek": (
        "<p>We believe pool care is more than a chore — it's a way to protect your home and give you back your time. "
        "Our mission is to deliver dependable, professional service where homeowners across "
        "{{custom_values.service_area}} never have to worry about the state of their pool.</p>",
        "<p>We coordinate the inspection with the homeowner or pool company, test before we dig and document what we "
        "find. You get a written leak report with what we tested, the source of water loss and the next repair "
        "step.</p>"),
    "heading-RTKdyfvPG3": ("<h1>Claim Your Free Pool Inspection Today</h1>", "<h1>Think You've Got a Pool Leak?</h1>"),
    "paragraph-xU6r3rPLoK": (
        "<p>Join hundreds of homeowners discovering the benefits of professional pool care — from crystal-clear water "
        "to total peace of mind. No experience needed. Just book your spot and let us handle the rest.</p>",
        "<p>Call or text {{custom_values.a2p_verification_number}} or request a free quote. Leak detection comes with "
        "a 6-month warranty when all recommended repairs are completed.</p>"),
    "button-b-25VqRNdF": (FREE, CTA),
    "button-ieKT0XJx7Mn": (FREE, CTA),
    "button-i2zBWr9deT": (FREE, CTA),
}
ABOUT_META = {"title": "About Poolheads | Pool Leak Detection & Repair in Magnolia, TX",
              "description": "Locally owned since 2020 in Magnolia, TX. Pool and spa leak detection and repair across "
                             "North Houston by an all-employee, licensed and insured crew."}

# ---- /faqs (12 items, numbered like the page) ----
FAQS = "rRWzI4sH2gyiK83vPeL8"
FAQS_TEXT = {"heading-Ghs3bI6RgK": ("<h1>Frequently Ask Questions</h1>", "<h1>Pool Leak Detection FAQs</h1>")}
FAQS_OLD = [
    "<h4>1. Do I need any experience to start pool service?</h4>",
    "<h4>2. What should I expect during my first visit?</h4>",
    "<h4>3. Is pool service safe for children and pets?</h4>",
    "<h4>4. What pool sizes and types do you service?</h4>",
    "<h4>5. Can I get a quote before committing to service?</h4>",
    "<h4>6. How much does weekly service cost?</h4>",
    "<h4>7. Do I need to be home during service?</h4>",
    "<h4>8. Do you offer one-time cleanups?</h4>",
    "<h4>9. My pool has a problem. Can you help?</h4>",
    "<h4>10. How often should my pool be serviced?</h4>",
    "<h4>11. Do you offer one-time or custom service visits?</h4>",
    "<h4>12. Is there a contract or long-term commitment?</h4>",
]
FAQS_NEW = [
    ("How can I tell if my pool is leaking or just evaporating?",
     "Run a 24-hour bucket test. Set a bucket of pool water on a step, mark both water levels and compare them a day "
     "later. If the pool drops more than the bucket, you likely have a leak. As a rule, 1/8 to 1/4 inch a day is "
     "typical evaporation in North Houston, and more than 1/2 inch a day is likely a leak."),
    ("How do I do a bucket test for a pool leak?",
     "Turn off the autofill, set a bucket on the top step and fill it to within an inch of the top. Mark the water "
     "level inside the bucket and the pool level on the outside. Run your equipment as normal for 24 hours, then "
     "compare the drops. If the pool dropped more than the bucket, it's leaking."),
    ("Is it normal for my pool to lose 1 inch of water a day?",
     "No. Typical evaporation here is 1/8 to 1/4 inch a day, and hot, windy weather can push it toward 1/2 inch. An "
     "inch a day is double that upper end. Run a bucket test, then call for pool leak detection."),
    ("Why does my pool lose more water when the pump is running?",
     "That usually points to a leak in the plumbing, meaning the pipes and fittings that carry water to and from the "
     "equipment. If the pool also drops with the pump off, the leak is more likely in the pool itself, such as a "
     "skimmer, light or crack. Pressure testing each line shows which one is leaking."),
    ("Where is the most common place for a pool leak?",
     "Pool leaks usually show up at skimmers, light niches, return fittings and the main drain. Underground suction "
     "and return lines and the equipment pad are the other big sources. On a pool with an attached spa, the spa lines "
     "and spillway can leak too. Our testing covers all of these."),
    ("How much does pool leak detection cost?",
     "The cost depends on what needs testing, including the plumbing lines, any attached spa, water features and "
     "equipment. We provide a quote before testing. The visit includes a detailed report and, when possible, a "
     "temporary repair."),
    ("Do you have to drain my pool to find a leak?",
     "No. We test with the pool full, using pressure testing, listening equipment, dye and a visual inspection. If a "
     "repair ever needs the water lowered, your leak report will explain why."),
    ("Will leak detection tear up my deck or yard?",
     "No. Our leak detection is non-invasive. Pressure testing finds the leaking line, and listening equipment tracks "
     "the leak along it. If an underground pipe needs repair, we dig only where testing found the leak, and you'll "
     "know the plan first."),
    ("What do I get with a leak detection visit?",
     "We test the pool and explain what we checked, where the leak is and what we recommend. You get a written "
     "report. When possible, we make a temporary repair during the visit. Leak detection has a 6-month warranty when "
     "all recommended repairs are completed."),
    ("Can you repair the leak after you find it?",
     "Yes. Our crew repairs underground and above-ground plumbing leaks and leaking fittings, including jets and "
     "returns. Leak repairs carry a 1- to 2-year warranty, depending on the repair. We quote the work before we "
     "begin."),
    ("Do you do spa and hot tub leak detection?",
     "Yes. We test the spa's lines, check the jets and spillway, and inspect the shared equipment pad. You'll receive "
     "a written report, and we make a temporary repair when possible."),
    ("Do you work with other pool service companies?",
     "Yes. Pool service companies around North Houston send us their leak detection and repair jobs. If you hit a "
     "leak you can't track down, or a repair you'd rather hand off, call or text us with the address and what you're "
     "seeing."),
]
FAQS_FAQ = {"faq-UasK5PjFcH": (FAQS_OLD, FAQS_NEW, "numbered")}
FAQS_META = {"title": "Pool Leak Detection FAQs | Poolheads",
             "description": "Answers about pool leak detection and repair in North Houston: bucket tests, normal "
                            "evaporation, cost, testing without draining, repairs and warranties."}

CONTACT = "CrFgk9ES0n50kQ5BdHcp"
CONTACT_META = {"title": "Contact Poolheads | Pool Leak Detection in North Houston",
                "description": "Call or text (936) 314-9255 or send us your details to schedule pool or spa leak "
                               "detection in The Woodlands, Magnolia, Tomball, Spring, Montgomery and Conroe."}

# /about-us photo grid (2 photo columns of 2): image-QLZ3A772Gb shows another company's name on the uniforms
# ("LIMPEZA DE PISCINAS VALDINO"); image-lNFcFMnjMF (chemicals being poured) goes too, so each column keeps one photo
# and both sit at the top (checked with a Playwright screenshot).
ABOUT_HIDE = ["image-QLZ3A772Gb", "image-lNFcFMnjMF"]

PAGES = {  # page → (label, text map, faq map, meta, hide)
    home.PAGE: ("/ (Home)", {}, {}, None, []),
    ABOUT: ("/about-us", ABOUT_TEXT, {}, ABOUT_META, ABOUT_HIDE),
    FAQS: ("/faqs", FAQS_TEXT, FAQS_FAQ, FAQS_META, []),
    CONTACT: ("/contact-us", {}, {}, CONTACT_META, []),
}

# ---- JSON-LD: autoGenerateSchema stores an AI-written schema per page in the schema-markup service
# (GET backend /schema-markup/schemas/{id}?locationId; id = page.versionHistory[0].schemaMarkupId; the builder saves
# with POST backend /schema-markup/schemas/save {locationId, ownerType: "funnel_page", ownerId: pageId, jsonLd,
# schemaMetadata}). The 15/12 01:44 run for /about-us and /faqs was written from the old copy → rewritten here. ----
LOGO = "https://msgsndr-private.storage.googleapis.com/locationPhotos/2d4debc2-1137-403f-845e-016e7d40e3a7.png"
BUSINESS = {"@type": "LocalBusiness", "@id": "#localbusiness", "name": "Pool Heads LLC",
            "description": "Pool and spa leak detection and repair for North Houston homeowners and pool companies. "
                           "Locally owned in Magnolia since 2020. Licensed & insured.",
            "image": LOGO, "telephone": "+19363149255",
            "address": {"@type": "PostalAddress", "addressLocality": "Magnolia", "addressRegion": "TX",
                        "addressCountry": "US"},
            "areaServed": ["The Woodlands, TX", "Magnolia, TX", "Tomball, TX", "Spring, TX", "Montgomery, TX",
                           "Conroe, TX"],
            "keywords": "pool leak detection, pool leak repair, spa leak detection, pool plumbing pressure testing"}
SCHEMA = {
    ABOUT: ({"@context": "https://schema.org", "@graph": [
        BUSINESS,
        {"@type": "AboutPage", "name": "About Pool Heads LLC",
         "description": "Locally owned leak detection & repair team in Magnolia, TX. Poolheads opened in 2020, is not "
                        "a franchise and has an all-employee crew. We test the pool and spa, explain where the water "
                        "is going and quote the repair.",
         "mainEntity": {"@id": "#localbusiness"}}]},
        [{"isAIGenerated": False, "schemaType": "LocalBusiness", "displayName": "LocalBusiness"},
         {"isAIGenerated": False, "schemaType": "AboutPage", "displayName": "AboutPage"}]),
    FAQS: ({"@context": "https://schema.org", "@graph": [
        {**BUSINESS, "@type": "HomeAndConstructionBusiness"},
        {"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQS_NEW]}]},
        [{"isAIGenerated": False, "schemaType": "HomeAndConstructionBusiness",
          "displayName": "HomeAndConstructionBusiness"},
         {"isAIGenerated": False, "schemaType": "FAQPage", "displayName": "FAQPage"}]),
}
RAW_OLD = re.compile(r"weekly|green pool|maintenance|Cody Fisher|Kristin Watson|Albert Flores|free (?:pool )?inspection",
                     re.I)
LIVE = {home.PAGE: "", ABOUT: "about-us", FAQS: "faqs", CONTACT: "contact-us"}
OLD_WORDS = re.compile(r"weekly|green pool|chemical balanc|cleanup|maintenance|free (?:pool )?inspection|500\+|"
                       r"Cody Fisher|Kristin Watson|Albert Flores|crystal[- ]clear|Affiliate content creators", re.I)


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


def edit(sections: list, text: dict, faq: dict, hide=(), phone=None, alt=None, require=True):
    """Edits elements in place. → (diff, problems). With require, every id in the maps must exist."""
    phone, alt = phone or {}, alt or {}
    diff, bad, seen = [], [], set()
    for s in sections:
        for nid, node in walk(s.get("elements") or []):
            ex = node["extra"]
            if nid in text:
                seen.add(nid)
                old, want = text[nid]
                cur = (ex.get("text") or {}).get("value")
                if cur == want:
                    pass
                elif cur != old:
                    bad.append(f"{nid}: texto atual {cur!r}")
                else:
                    ex["text"]["value"] = want
                    diff.append((nid, old, want))
            if nid in faq:
                seen.add(nid)
                old_heads, new_items, style = faq[nid]
                items = ex["faqList"]["value"]
                heads = [i["heading"] for i in items]
                want = [f"<h4>{n}. {q}</h4>" if style else f"<h4>{q}</h4>" for n, (q, _) in enumerate(new_items, 1)]
                if heads == want:
                    pass
                elif heads != old_heads:
                    bad.append(f"{nid}: perguntas atuais {heads}")
                else:
                    for item, h, (q, a) in zip(items, want, new_items):
                        diff.append((f"{nid}#{item['id']}", f"{item['heading']} {item['text']}", f"{h} <p>{a}</p>"))
                        item["heading"], item["text"] = h, f"<p>{a}</p>"
            if nid in hide:
                seen.add(nid)
                vis = ex.setdefault("visibility", {"value": {}})["value"]
                if not (vis.get("hideDesktop") and vis.get("hideMobile")):
                    vis.update({"hideDesktop": True, "hideMobile": True})
                    diff.append((nid, "visível", "oculto"))
            if nid in phone:
                seen.add(nid)
                cur = (ex.get("phoneNumber") or {}).get("value")
                if cur != phone[nid]:
                    ex["phoneNumber"]["value"] = phone[nid]
                    diff.append((f"{nid} phoneNumber", cur, phone[nid]))
            if nid in alt:
                seen.add(nid)
                old, want = alt[nid]
                ip = (ex.get("imageProperties") or {}).get("value") or {}
                if ip.get("altText") == old:
                    ip["altText"] = want
                    diff.append((f"{nid} alt", old, want))
                elif ip.get("altText") != want:
                    bad.append(f"{nid}: alt atual {ip.get('altText')!r}")
    if require:
        missing = (set(text) | set(faq) | set(hide) | set(phone) | set(alt)) - seen
        bad += [f"{m}: elemento não encontrado" for m in sorted(missing)]
    return diff, bad


def global_edit(sections: list):
    return edit(sections, G_TEXT, G_FAQ, G_HIDE, G_PHONE, G_ALT)


def sync_page(data: dict, gsecs: list) -> list[str]:
    """Page copies of global sections ← the (new) global sections; keeps the page's sequence/pageId."""
    by_id = {g["id"]: g for g in gsecs}
    out = []
    for i, s in enumerate(data["sections"]):
        if s.get("isGlobal") and s["id"] in by_id:
            new = copy.deepcopy(by_id[s["id"]])
            for k in ("sequence", "pageId", "funnelId", "locationId"):
                if k in s:
                    new[k] = s[k]
            if new != s:
                data["sections"][i] = new
                out.append(s["id"])
    return out


def visible_text(html: str) -> str:
    html = re.sub(r"(?s)<(script|style|noscript)[^>]*>.*?</\1>", " ", html)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "plan"
    if mode not in ("plan", "apply"):
        print(__doc__)
        return 2
    load_dotenv()
    a = Agency()
    funnel = a.get(BACKEND, f"/funnels/funnel/fetch/{FUNNEL}")["data"]
    assert funnel["locationId"] == LOC
    gsecs = requests.get(funnel["globalSectionsUrl"], timeout=60).json()
    assert {g["id"] for g in gsecs} == GLOBAL_IDS, [g["id"] for g in gsecs]
    new_g = copy.deepcopy(gsecs)
    gdiff, problems = global_edit(new_g)
    print(f"== global sections (funnel {FUNNEL}, version {funnel.get('globalSectionVersion')})")
    for nid, b, x in gdiff:
        print(f"[{nid}]\n  - {b}\n  + {x}")

    pages = {}
    for pid, (label, text, faq, meta, hide) in PAGES.items():
        page = a.get(BACKEND, f"/funnels/page/{pid}")
        assert page["locationId"] == LOC and page["funnelId"] == FUNNEL, pid
        data = requests.get(page["pageDataDownloadUrl"], timeout=60).json()
        new = copy.deepcopy(data)
        diff, bad = edit(new["sections"], text, faq, hide)
        problems += [f"{label} {b}" for b in bad]
        synced = sync_page(new, new_g)
        mdiff = [(k, (page.get("meta") or {}).get(k), v) for k, v in (meta or {}).items()
                 if (page.get("meta") or {}).get(k) != v]
        pages[pid] = (page, data, new, {**(page.get("meta") or {}), **(meta or {})})
        print(f"\n== {label} {pid}")
        for nid, b, x in diff:
            print(f"[{nid}]\n  - {b}\n  + {x}")
        for k, b, x in mdiff:
            print(f"[meta.{k}]\n  - {b!r}\n  + {x!r}")
        if synced:
            print("  cópias locais das seções globais ← global:", ", ".join(synced))
        left = OLD_WORDS.findall(visible_text(json.dumps(
            [s for s in new["sections"] if not s.get("isGlobal")], ensure_ascii=False).replace("\\u003C", "<")))
        if left:
            print("  ainda sobra (fora das globais):", sorted(set(left)))
    schemas = {}
    for pid, (page, _, _, _) in pages.items():
        sid = next((v.get("schemaMarkupId") for v in page.get("versionHistory") or [] if v.get("schemaMarkupId")), None)
        cur = a.call("GET", BACKEND, f"/schema-markup/schemas/{sid}", params={"locationId": LOC}) if sid else None
        cur = (cur.get("data") or cur) if cur else None
        old = sorted({m.lower() for m in RAW_OLD.findall(json.dumps(cur or {}, ensure_ascii=False))})
        if pid in SCHEMA and cur and old:  # only a schema that still has old text (a fresh auto one is fine)
            schemas[pid] = cur
            print(f"\n== schema {PAGES[pid][0]} {sid} v{cur['version']}: {old or 'sem termos antigos'} → reescrito "
                  f"(tipos {[m['schemaType'] for m in SCHEMA[pid][1]]})")
        elif old:
            problems.append(f"schema {PAGES[pid][0]} {sid} ainda com {old} e sem texto novo definido")
    gl = OLD_WORDS.findall(visible_text(json.dumps(new_g, ensure_ascii=False)))
    if gl:
        print("\nglobais ainda com:", sorted(set(gl)))
    for p in problems:
        print("✗", p)
    if problems:
        print("dados mudaram desde o plano: nada gravado")
        return 1
    if mode == "plan":
        return 0

    stamp = time.strftime("%Y%m%d-%H%M%S")
    BDIR.mkdir(parents=True, exist_ok=True)
    (BDIR / f"a2p-global-sections-{FUNNEL}-{stamp}.json").write_text(
        json.dumps({"funnel": funnel, "globalSections": gsecs}, ensure_ascii=False))
    for pid, (page, data, _, _) in pages.items():
        (BDIR / f"lp-{pid}-{stamp}.json").write_text(json.dumps({"page": page, "pageData": data}, ensure_ascii=False))
    print(f"\nbackup: backup/poolheads/*-{stamp}.json")

    # 1. global sections (same call as the page builder's uploadGlobalSections)
    cur = funnel.get("globalSectionVersion") or 0
    if new_g == gsecs:
        print("global sections já iguais: não regravadas")
    nxt = 1 if not cur or cur >= 4 else cur + 1
    body = [{k: v for k, v in g.items() if k not in ("sequence", "pageId")} for g in new_g]
    if new_g != gsecs:
        res = a.call("POST", BACKEND, f"/funnels/builder/global-sections/{FUNNEL}",
                     body={"version": nxt, "sectionData": body})
        print("global sections →", {k: (str(v)[:60] if v else v) for k, v in (res or {}).items()})
    # 2. pages (live save only when something changed; copies of global sections already match).
    # Each live save makes the auto-schema run again ("system" entry in versionHistory a few s later): wait for it,
    # so the hand-written JSON-LD below is the last write.
    for pid, (page, data, new, meta) in pages.items():
        if new == data and meta == page.get("meta"):
            continue
        history = page.get("versionHistory") or [{}]
        a.call("POST", BACKEND, f"/funnels/builder/autosave/{pid}",
               body={"funnelId": FUNNEL, "pageData": new, "pageVersion": page.get("pageVersion") or 1,
                     "pageType": "live", "manualSave": True, "meta": meta,
                     "integrations": history[0].get("integrations") or {}})
        if meta != page.get("meta"):
            a.call("POST", BACKEND, f"/funnels/funnel/funnel-page/{pid}", body={"meta": meta})
        print("   ✓ salvo", PAGES[pid][0])
        if pid in schemas:
            for _ in range(15):
                time.sleep(4)
                vh = a.get(BACKEND, f"/funnels/page/{pid}").get("versionHistory") or [{}]
                if vh[0].get("updatedBy") == "system" and vh[0].get("updatedAt", "") > (history[0].get("updatedAt") or ""):
                    print("     schema automático regerado:", vh[0].get("schemaMarkupId"))
                    break

    # 3. JSON-LD (after the page saves, which may queue an automatic regeneration)
    for pid, cur in schemas.items():
        (BDIR / f"schema-{pid}-{stamp}.json").write_text(json.dumps(cur, ensure_ascii=False))
        res = a.call("POST", BACKEND, "/schema-markup/schemas/save",
                     body={"locationId": LOC, "ownerType": "funnel_page", "ownerId": pid,
                           "jsonLd": SCHEMA[pid][0], "schemaMetadata": SCHEMA[pid][1]})
        d = (res or {}).get("data") or res or {}
        print(f"   ✓ schema {PAGES[pid][0]}: {cur['id']} v{cur['version']} → {d.get('id')} v{d.get('version')}")
        # save creates a new schema record; the page serves the one in versionHistory[0]. A page that was just saved
        # picks it up by itself; otherwise a live re-save with schemaMarkupId links it (as the builder does).
        time.sleep(3)
        p2 = a.get(BACKEND, f"/funnels/page/{pid}")
        if (p2.get("versionHistory") or [{}])[0].get("schemaMarkupId") != d.get("id"):
            d2 = requests.get(p2["pageDataDownloadUrl"], timeout=60).json()
            h2 = p2.get("versionHistory") or [{}]
            a.call("POST", BACKEND, f"/funnels/builder/autosave/{pid}",
                   body={"funnelId": FUNNEL, "pageData": d2, "pageVersion": p2.get("pageVersion") or 1,
                         "pageType": "live", "manualSave": True, "meta": p2["meta"],
                         "integrations": h2[0].get("integrations") or {}, "schemaMarkupId": d.get("id")})
            print("     página re-salva com o schema novo")

    # 4. re-read
    ok = True
    for _ in range(8):
        time.sleep(4)
        f2 = a.get(BACKEND, f"/funnels/funnel/fetch/{FUNNEL}")["data"]
        g2 = requests.get(f2["globalSectionsUrl"], timeout=60).json()
        redo, bad = global_edit(copy.deepcopy(g2))
        if not redo and not bad:
            break
    print(f"funnel globalSectionVersion {funnel.get('globalSectionVersion')} → {f2.get('globalSectionVersion')};"
          f" global ok: {not redo and not bad}")
    ok &= not redo and not bad
    for pid, (page, data, _, meta) in pages.items():
        p2 = a.get(BACKEND, f"/funnels/page/{pid}")
        d2 = requests.get(p2["pageDataDownloadUrl"], timeout=60).json()
        label, text, faq, _, hide = PAGES[pid]
        redo, bad = edit(copy.deepcopy(d2)["sections"], text, faq, hide)
        forms = [json.dumps(x).count('"formId"') for x in (data, d2)]
        good = not redo and not bad and forms[0] == forms[1] and p2["meta"].get("title") == meta.get("title")
        ok &= good
        print(f"   {'✓' if good else '✗'} {label} (forms {forms}, title {p2['meta'].get('title')!r})")
    print("conferir ao vivo em ~1-2 min (cache 60 s)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
