#!/usr/bin/env python3
"""Pool Duck Lakewood Ranch: real Lakewood Ranch Google reviews on the Google + FB ad landing pages (Val 18/12).

    GHL_AGENCY=poolduck python3 scripts/pd_lwr_reviews.py            # plan (nothing written)
    GHL_AGENCY=poolduck python3 scripts/pd_lwr_reviews.py --apply    # backup + live save + re-read check

The "Website Big Bold Testimonials" section (below the form block) had one Wesley Chapel review (Dennell M.) and was
hidden by pd_lwr_nopromo.py. Val sent 4 reviews from the LWR Google Business Profile (thread 1a286818af4d71f3,
Caroline first). This rewrites the left column as heading + 4 x (quote + name), hides the Google/Yelp/Facebook/BBB
badge image (only Google reviews are confirmed for LWR) and shows the section again. Drift check first.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time

import requests

from _common import ROOT, load_dotenv
from pd_lwr_nopromo import LWR, PAGES

from cli_anything.gohighlevel.utils.agency import BACKEND, Agency

SECTION = "section-IRCKCP3FSf"
COL = "col-ke67nsdQsW"
HEAD, PARA, NAME, IMG = "heading-17KeNEsgwQ", "paragraph-GVuf8RvmmK", "bulletList-8xZ4rIE1uG", "image-mqRxHD0cTT"
OLD_HEAD = "<h1><strong>Pool Duck is a Lifesaver!</strong></h1>"
NEW_HEAD = "<h1><strong>What Our Lakewood Ranch Customers Say</strong></h1>"
REVIEWS = [  # (name as shown, quote) — order from Val; obvious typos fixed only
    ("Caroline N.", "Pool Duck is AMAZING! Always on time, always courteous, they go above and beyond to be helpful. "
                    "They also send an email with photos before and after every time they’re here. Highly recommend!"),
    ("Nikki D.", "We have been using Pool Duck to care for our pool for quite some time and they do an absolutely "
                 "fabulous job at very fair pricing. The technician is punctual, and they send photos of before and "
                 "after the service. Great communication from Connie in the office, too. 5 stars all around!"),
    ("Jean B.", "Service and maintenance has been the best we have had. The team is knowledgeable and courteous. "
                "Connie in their office is on top of everything and a pleasure to work with. Highly recommend!!!!"),
    ("Joann H.", "So happy with Pool Duck’s care of my pool. They are so knowledgeable and always so nice."),
]


def rid(prefix: str, i: int) -> str:
    return f"{prefix}-LwrReview{i}"


def edit(data: dict) -> tuple[list[str], list[str]]:
    notes, drift = [], []
    sec = next((s for s in data["sections"] if s["id"] == SECTION), None)
    if not sec:
        return notes, [f"{SECTION} não achada"]
    els = {e["id"]: e for e in sec["elements"]}
    col, head, para, name, img = (els.get(k) for k in (COL, HEAD, PARA, NAME, IMG))
    done = bool(col) and col["child"][1:2] == [rid("paragraph", 1)]  # already rewritten (old elements gone)
    if not all((col, head, img)) or not (done or (para and name)):
        return notes, ["elementos não achados"]
    want_child = [HEAD] + [x for i in range(1, 5) for x in (rid("paragraph", i), rid("bulletList", i))] + [IMG]
    if col["child"] == want_child:
        pass
    elif col["child"] == [HEAD, PARA, NAME, IMG] and head["extra"]["text"]["value"] == OLD_HEAD \
            and "Dennell" in name["extra"]["text"]["value"]:
        head["extra"]["text"]["value"] = NEW_HEAD
        new_els = []
        for i, (who, quote) in enumerate(REVIEWS, 1):
            p = copy.deepcopy(para)
            p["id"] = rid("paragraph", i)
            p["extra"]["nodeId"] = "c" + p["id"]
            p["extra"]["text"]["value"] = f"<p><br><em>“{quote}”</em></p>"
            n = copy.deepcopy(name)
            n["id"] = rid("bulletList", i)
            n["extra"]["nodeId"] = "c" + n["id"]
            n["extra"]["text"]["value"] = f"<ul><li><p><strong>{who}</strong> · ⭐⭐⭐⭐⭐ Google review</p></li></ul>"
            new_els += [p, n]
        sec["elements"] = [e for e in sec["elements"] if e["id"] not in (PARA, NAME)] + new_els
        col["child"] = want_child
        notes.append(f"coluna: Dennell (Wesley Chapel) → {', '.join(w for w, _ in REVIEWS)}")
    else:
        drift.append(f"child inesperado {col['child']}")
    for node, label in ((img["extra"], "imagem selos"), (sec["metaData"]["extra"], "seção")):
        vis = node.setdefault("visibility", {"value": {}})["value"]
        target = label == "imagem selos"  # image hidden, section shown
        if bool(vis.get("hideDesktop")) != target or bool(vis.get("hideMobile")) != target:
            vis.update({"hideDesktop": target, "hideMobile": target})
            notes.append(f"{label}: {'oculta' if target else 'visível'}")
    return notes, drift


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
        new = json.loads(json.dumps(data))
        notes, drift = edit(new)
        print(f"== {label} ({pid})")
        for n in notes:
            print("   ", n)
        for d in drift:
            print("    DRIFT", d)
        if drift:
            bad += 1
            continue
        if not args.apply or not notes:
            continue
        (bdir / f"page-{pid}-{stamp}.json").write_text(json.dumps({"page": page, "pageData": data}, ensure_ascii=False))
        history = page.get("versionHistory") or [{}]
        a.call("POST", BACKEND, f"/funnels/builder/autosave/{pid}",
               body={"funnelId": page["funnelId"], "pageData": new, "pageVersion": page.get("pageVersion") or 1,
                     "pageType": "live", "manualSave": True, "meta": page.get("meta") or {},
                     "integrations": history[0].get("integrations") or {}})
        ok = False
        for _ in range(6):
            time.sleep(3)
            after = a.get(BACKEND, f"/funnels/page/{pid}")
            saved = requests.get(after["pageDataDownloadUrl"], timeout=60).json()
            redo, dr = edit(saved)
            if not redo and not dr:
                ok = True
                break
        bad += not ok
        print(f"    {'✓' if ok else '✗ VERIFICAR'} salvo")
    if args.apply:
        time.sleep(30)  # the live save queues an automatic JSON-LD regeneration: let it land first
    for pid, label in PAGES.items():
        bad += not fix_schema(a, pid, label, args.apply, bdir, stamp)
    return 1 if bad else 0


def fix_schema(a: Agency, pid: str, label: str, apply: bool, bdir, stamp: str) -> bool:
    """autoGenerateSchema keeps the old Wesley Chapel review in the page JSON-LD → the 4 LWR reviews instead."""
    page = a.get(BACKEND, f"/funnels/page/{pid}")
    sid = next((v.get("schemaMarkupId") for v in page.get("versionHistory") or [] if v.get("schemaMarkupId")), None)
    cur = a.call("GET", BACKEND, f"/schema-markup/schemas/{sid}", params={"locationId": LWR}) if sid else None
    if not cur or "Dennell" not in json.dumps(cur.get("jsonLd"), ensure_ascii=False):
        print(f"== schema {label}: ok (sem review antiga)")
        return True
    ld = copy.deepcopy(cur["jsonLd"])
    biz = [g for g in ld.get("@graph", [ld]) if "review" in g]
    for g in biz:
        g["review"] = [{"@type": "Review", "author": {"@type": "Person", "name": who}, "reviewBody": quote,
                        "reviewRating": {"@type": "Rating", "ratingValue": "5", "bestRating": "5"}}
                       for who, quote in REVIEWS]
    print(f"== schema {label} {sid} v{cur['version']}: review Dennell → 4 reviews LWR")
    if not apply:
        return True
    (bdir / f"schema-{pid}-{stamp}.json").write_text(json.dumps(cur, ensure_ascii=False))
    res = a.call("POST", BACKEND, "/schema-markup/schemas/save",
                 body={"locationId": LWR, "ownerType": "funnel_page", "ownerId": pid, "jsonLd": ld,
                       "schemaMetadata": cur.get("schemaMetadata") or []})
    d = (res or {}).get("data") or res or {}
    time.sleep(3)
    p2 = a.get(BACKEND, f"/funnels/page/{pid}")
    if (p2.get("versionHistory") or [{}])[0].get("schemaMarkupId") != d.get("id"):
        d2 = requests.get(p2["pageDataDownloadUrl"], timeout=60).json()
        h2 = p2.get("versionHistory") or [{}]
        a.call("POST", BACKEND, f"/funnels/builder/autosave/{pid}",
               body={"funnelId": p2["funnelId"], "pageData": d2, "pageVersion": p2.get("pageVersion") or 1,
                     "pageType": "live", "manualSave": True, "meta": p2.get("meta") or {},
                     "integrations": h2[0].get("integrations") or {}, "schemaMarkupId": d.get("id")})
        print("    página re-salva com o schema novo")
    print(f"    ✓ schema {d.get('id')} v{d.get('version')}")
    return True


if __name__ == "__main__":
    sys.exit(main())
