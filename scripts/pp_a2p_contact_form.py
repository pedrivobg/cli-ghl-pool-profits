#!/usr/bin/env python3
"""A2P site: the /contact-us form of the "New A2P Verification" website must be a real form of the account.

    pp_a2p_contact_form.py plan [--only <name>]...     read-only, every sub-account (or only the named ones)
    pp_a2p_contact_form.py apply --only <name>...      fix the named sub-accounts (never all at once)

The snapshot/clone leaves the form element on /contact-us with `formId: "none"` (or the id of a form from another
location) → the page shows "Unable to find form" and the A2P review fails the opt-in check (Cleverblu 24/11: 14/23;
pointing it at the account's "Landing Page - Optin Form" → 23/23). Fix: every form element of the A2P website's
/contact-us page (inline and popups) → the account's "Landing Page - Optin Form", saved as the live page
(POST backend /funnels/builder/autosave/{pageId} with pageType "live"; docs/poolduck-lakewood-ranch.md).
Idempotent: an element whose form id is already a form of that location is left alone.
Backup of page + page data in backup/<slug>/a2p-contact-us-<pageId>-<stamp>.json before saving.
Used by pp_new_account.py (step 4, A2P site).
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import requests

from _common import ROOT, load_dotenv, slugify

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency, match_location  # noqa: E402

OPTIN = "Landing Page - Optin Form"


def form_elements(data):
    """Every node of the page JSON (sections, popups) whose extra has a formId."""
    if isinstance(data, dict):
        ex = data.get("extra")
        if isinstance(ex, dict) and isinstance(ex.get("formId"), dict):
            yield data
        for v in data.values():
            yield from form_elements(v)
    elif isinstance(data, list):
        for v in data:
            yield from form_elements(v)


def contact_pages(a: Agency, lid: str) -> list[tuple[dict, str]]:
    """(funnel, page id) of the /contact-us step of each A2P website of the location."""
    out = []
    for f in a.get(SERVICES, "/funnels/funnel/list", {"locationId": lid}).get("funnels", []):
        if "a2p" not in (f.get("name") or "").lower():
            continue
        for s in f.get("steps") or []:
            if (s.get("url") or "").strip("/").lower().startswith("contact-us"):
                out += [(f, pid) for pid in s.get("pages") or []]
    return out


def location_forms(a: Agency, lid: str) -> dict[str, str]:
    """form id → name (all forms of the location)."""
    forms, skip = {}, 0
    while True:
        r = a.call("GET", BACKEND, "/forms/", params={"locationId": lid, "limit": 100, "skip": skip})
        batch = r.get("forms") or []
        forms.update({x.get("_id") or x.get("id"): x.get("name") for x in batch})
        skip += len(batch)
        if not batch or skip >= (r.get("total") or 0):
            return forms


def check(a: Agency, lid: str) -> list[dict]:
    """One row per /contact-us page: {page, funnel, page_data, bad: [(element id, formId)], target: {value, text}|None}."""
    pages = contact_pages(a, lid)
    if not pages:
        return []
    forms = location_forms(a, lid)
    optin = next((i for i, n in forms.items() if (n or "").strip().lower() == OPTIN.lower()), None)
    rows = []
    for f, pid in pages:
        page = a.get(BACKEND, f"/funnels/page/{pid}")
        data = requests.get(page["pageDataDownloadUrl"], timeout=60).json()
        els = list(form_elements(data))
        bad = [(e.get("id"), dict(e["extra"]["formId"])) for e in els if e["extra"]["formId"].get("value") not in forms]
        rows.append({"funnel": f, "page": page, "page_data": data, "elements": len(els), "bad": bad,
                     "target": {"value": optin, "text": OPTIN} if optin else None})
    return rows


def describe(row: dict) -> str:
    f, page = row["funnel"], row["page"]
    head = f"A2P /contact-us ({f.get('name')}, page {page['_id']})"
    if not row["elements"]:
        return f"{head}: no form element on the page"
    if not row["bad"]:
        return f"{head}: form ok"
    what = ", ".join(f"{eid} = {fid.get('value')!r} ({fid.get('text')!r})" for eid, fid in row["bad"])
    tgt = f"→ {OPTIN} {row['target']['value']}" if row["target"] else f"— no {OPTIN!r} in the account"
    return f"{head}: form not from this account: {what} {tgt}"


def save_live(a: Agency, page: dict, data: dict) -> None:
    """Same body as the builder's "Save" (pd_lwr_pages.py); without pageType "live" it stays a draft."""
    history = page.get("versionHistory") or [{}]
    a.call("POST", BACKEND, f"/funnels/builder/autosave/{page['_id']}",
           body={"funnelId": page["funnelId"], "pageData": data, "pageVersion": page.get("pageVersion") or 1,
                 "pageType": "live", "manualSave": True, "meta": page.get("meta") or {},
                 "integrations": history[0].get("integrations") or {}})


def fix(a: Agency, lid: str, name: str, apply: bool) -> list[str]:
    """Lines to print; with apply, back up + save + re-read until the page shows the account's form."""
    out = []
    rows = check(a, lid)
    if not rows:
        return ["A2P /contact-us: no A2P website with a /contact-us page"]
    for row in rows:
        out.append(describe(row) + (" ✓" if apply and row["bad"] and row["target"] else ""))
        if not (apply and row["bad"] and row["target"]):
            continue
        page, data = row["page"], row["page_data"]
        bdir = ROOT / "backup" / slugify(name)
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        (bdir / f"a2p-contact-us-{page['_id']}-{stamp}.json").write_text(
            json.dumps({"page": page, "pageData": data}, ensure_ascii=False))
        bad_ids = {eid for eid, _ in row["bad"]}
        new = json.loads(json.dumps(data))
        for e in form_elements(new):
            if e.get("id") in bad_ids:
                e["extra"]["formId"] = dict(row["target"])
        save_live(a, page, new)
        for _ in range(8):  # page reads lag behind writes
            time.sleep(4)
            after = [r for r in check(a, lid) if r["page"]["_id"] == page["_id"]]
            if after and not after[0]["bad"]:
                out.append(f"   verified: page data {after[0]['page']['pageDataUrl'][-12:]} has form {row['target']['value']}")
                break
        else:
            out.append("   ✗ VERIFY: re-read still shows a form that is not from this account")
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["plan", "apply"])
    p.add_argument("--only", action="append", default=[], help="sub-account name (repeatable)")
    args = p.parse_args()
    if args.cmd == "apply" and not args.only:
        sys.exit("apply needs --only <name>")
    a = Agency()
    locs = a.locations()
    todo = [match_location(locs, n) or sys.exit(f"not found: {n}") for n in args.only] if args.only else locs
    problems = []
    for loc in sorted(todo, key=lambda l: (l.get("name") or "").lower()):
        try:
            lines = fix(a, loc["id"], loc["name"], args.cmd == "apply")
        except Exception as e:  # noqa: BLE001
            lines = [f"ERROR {str(e)[:200]}"]
        flag = any("not from this account" in l or "ERROR" in l for l in lines)
        if args.only or flag or args.cmd == "apply":
            print(f"== {loc['name']} ({loc['id']})")
            print("\n".join("   " + l for l in lines))
        if flag:
            problems.append(loc["name"])
    if not args.only:
        print(f"\n{len(problems)} sub-account(s) with a /contact-us form that is not theirs: {', '.join(problems) or '—'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
