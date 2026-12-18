#!/usr/bin/env python3
"""Pool Duck Wesley Chapel: lead source tags with Ed's standard names (Val, ClickUp chat 18/12).

    GHL_AGENCY=poolduck python3 scripts/pdwc_source_tags.py            # plan → reports/pdwc-source-tags.json
    GHL_AGENCY=poolduck python3 scripts/pdwc_source_tags.py --apply    # adds the tags of the saved plan
    GHL_AGENCY=poolduck python3 scripts/pdwc_source_tags.py --workflows [--apply]  # standard tag next to the old one
                                                                       # in the live Add Tag steps (new leads)

Only non-customer contacts without any source tag, and only a CONFIRMED source (Val: "for older leads only add a
source tag if we can confirm where they came from"):
- first inbound call/text → the line: AdWords → "google ads", LSA → "lsa ads", Facebook Leads → "facebook ads",
  "Pool Duck" (813) 606-0773 = the number on the Google Business Profile → "gbp/website call in";
- a form as the contact's source: website form → "website form fill" (Google/Facebook ad forms → the ad tag);
- contacts that already carry an old source tag get the standard one too (old one kept: ~40 scripts and the
  workflows read the old names; renaming is January's plan with Ed): gbp, google adwords, google lead form,
  won adwords, google lsa, fb leads, form fill.
Unknown (chat widget, outbound first, no activity, job applicants, spam) → no tag. Tags are only added. Before
--apply every workflow trigger of the account is checked: a "tag added" trigger on any of the new tags → stop.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
import time

from _common import ROOT, load_dotenv
from pp_source_audit import TYPES, all_contacts

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC = "uJr8H2qaQM5ffZxeYFqn"
LINES = {"+18138157946": "google ads", "+18139347946": "lsa ads", "+18136703825": "facebook ads",
         "+18136060773": "gbp/website call in"}
OLD = {"gbp": "gbp/website call in", "google adwords": "google ads", "google lead form": "google ads",
       "won adwords": "google ads", "google lsa": "lsa ads", "fb leads": "facebook ads", "form fill": "website form fill"}
STD_SRC = set(LINES.values()) | {"website form fill", "referral", "mailer ads", "yelp ads", "flyer ads"}
CUST = {"existing customer", "active client", "past client", "wesley chapel customers", "poolbrain import",
        "current customer", "recurring customer", "won weekly", "active residential client", "pool duck customer",
        "inactive residential client", "new client", "new residential client", "current weekly service"}
SKIP = {"spam", "spam likely", "zz test"}
ADS = {"google adwords", "google lead form", "won adwords", "fb leads", "google lsa"}


def std(tags) -> set[str]:
    """Standard names for the old source tags; "form fill" next to an ad tag = the ad's form, not the website."""
    tags = set(tags)
    return {OLD[t] for t in tags if t in OLD and not (t == "form fill" and tags & ADS)} - tags


_call = Agency.call


def _retry_call(self, method, host, path, *args, **kw):  # GHL answered 503 "upstream connect error" in bursts (18/12)
    for k in range(5):
        try:
            return _call(self, method, host, path, *args, **kw)
        except Exception as e:  # noqa: BLE001
            if k == 4 or not any(c in str(e)[:4] for c in ("502", "503", "504")) and "timed out" not in str(e):
                raise
            time.sleep(5 * (k + 1))


Agency.call = _retry_call
REPORT = ROOT / "reports" / "pdwc-source-tags.json"


def form_tag(src: str) -> str | None:
    low = src.lower()
    if not low or low in ("quickbooks", "chat widget") or "apply to work" in low:
        return None
    if "google" in low or "adwords" in low or "landing" in low:
        return "google ads"
    if "facebook" in low or "fb " in low:
        return "facebook ads"
    return "website form fill"


def first_inbound(a: Agency, cid: str, own: set[str]) -> tuple[str, str | None]:
    convs = a.call("GET", SERVICES, "/conversations/search", params={"locationId": LOC, "contactId": cid}).get(
        "conversations", [])
    msgs = []
    for conv in convs:
        m = a.call("GET", SERVICES, f"/conversations/{conv['id']}/messages", params={"limit": 100})
        msgs += m["messages"]["messages"] if isinstance(m.get("messages"), dict) else m.get("messages", [])
    msgs = [x for x in msgs if TYPES.get(x.get("type")) in ("call", "sms")]
    if not msgs:
        return "no call/text", None
    x = min(msgs, key=lambda x: x["dateAdded"])
    if x.get("direction") != "inbound":
        return "outbound first", None
    d = a.call("GET", SERVICES, f"/conversations/messages/{x['id']}")
    d = d.get("message", d)
    to = d.get("to") or ""
    if to not in LINES:  # IVR: the dialed number is in meta.ivr
        to = next((v.get("to") for v in ((d.get("meta") or {}).get("ivr") or {}).values() if v.get("to") in LINES), to)
    return (f"inbound {TYPES[x['type']]} → {to}", LINES.get(to)) if to in LINES else (f"inbound → {to}", None)


def plan(a: Agency) -> list[dict]:
    nums = a.call("GET", SERVICES, f"/phone-system/numbers/location/{LOC}").get("numbers", [])
    own = {n["phoneNumber"] for n in nums} | {n.get("forwardingNumber") for n in nums} | \
        {u.get("phone") for u in a.users(LOC)}
    out = []
    contacts = all_contacts(a, LOC)
    for i, c in enumerate(contacts):
        tags = set(c.get("tags") or [])
        if tags & CUST or tags & SKIP or c.get("phone") in own or "apply to work" in (c.get("source") or "").lower():
            continue
        add = std(tags)
        if tags & (set(OLD) | STD_SRC):
            why = "old source tag"
        else:
            src = (c.get("source") or "").strip()
            t = form_tag(src)
            if t:
                why, add = f"form: {src}", {t}
            else:
                for k in range(4):
                    try:
                        why, t = first_inbound(a, c["id"], own)
                        break
                    except Exception as e:  # noqa: BLE001 (GHL 503/timeouts)
                        why, t = f"erro: {str(e)[:60]}", None
                        time.sleep(5 * (k + 1))
                add = {t} if t else set()
                if src:
                    why = f"source {src}; {why}"
        out.append({"id": c["id"], "name": c.get("contactName") or "", "added": str(c.get("dateAdded"))[:10],
                    "why": why, "tags": sorted(add)})
        if i % 200 == 199:
            print(f"   … {i + 1}/{len(contacts)}", flush=True)
    return out


def tag_triggers(a: Agency, new: set[str]) -> list[str]:
    hits = []
    for wf in a.workflows(LOC):
        for t in a.triggers(LOC, wf["id"]):
            blob = json.dumps(t).lower()
            if "tag" in (t.get("type") or "") and any(f'"{n}"' in blob for n in new):
                hits.append(f"{wf.get('name')} [{wf.get('status')}] {t.get('type')}")
    return hits


def workflows(a: Agency, apply: bool) -> None:
    """Add Tag steps that add an old source tag → the standard name in the same step (new leads get both)."""
    bdir = ROOT / "backup" / "poolduck-wesley-chapel"
    bdir.mkdir(parents=True, exist_ok=True)
    for wf in a.workflows(LOC):
        full = a.workflow(LOC, wf["id"])
        changed = []
        for step in (full.get("workflowData") or {}).get("templates") or []:
            if step.get("type") != "add_contact_tag":
                continue
            tags = (step.get("attributes") or {}).get("tags") or []
            extra = sorted(std(tags))
            if extra:
                step["attributes"]["tags"] = tags + sorted(set(extra))
                changed.append(f"{step.get('name')}: {tags} + {sorted(set(extra))}")
        if not changed:
            continue
        print(f"== {wf.get('name')} [{wf.get('status')}]", *changed, sep="\n   ")
        if apply:
            (bdir / f"{wf['id']}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(
                a.workflow(LOC, wf["id"]), ensure_ascii=False))
            tpl = full["workflowData"]["templates"]
            a.call("PUT", BACKEND, f"/workflow/{LOC}/{wf['id']}", body={
                "name": full["name"], "version": full.get("version", 1), "status": full["status"],
                "parentId": full.get("parentId"), "allowMultiple": full.get("allowMultiple", False),
                "workflowData": {"templates": tpl}})
            time.sleep(4)
            got = a.workflow(LOC, wf["id"])
            ok = got["status"] == full["status"] and len(got["workflowData"]["templates"]) == len(tpl) and all(
                not std((s.get("attributes") or {}).get("tags") or [])
                for s in got["workflowData"]["templates"] if s.get("type") == "add_contact_tag")
            print("   ✓ salvo" if ok else "   ✗ VERIFICAR")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--workflows", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    if args.workflows:
        workflows(a, args.apply)
        return 0
    if args.apply:
        rows = json.loads(REPORT.read_text())
    else:
        rows = plan(a)
        REPORT.parent.mkdir(exist_ok=True)
        REPORT.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    by = collections.Counter((r["why"] if not r["why"].startswith(("form", "source")) else r["why"][:45],
                              tuple(r["tags"])) for r in rows)
    for (why, tags), n in by.most_common(40):
        print(f"   {n:5}  {why:50} → {list(tags) or '-'}")
    todo = [r for r in rows if r["tags"]]
    print(f"   {len(todo)} contatos ganham tag · plano {REPORT}")
    if not args.apply:
        return 0
    new = {t for r in todo for t in r["tags"]}
    hits = tag_triggers(a, new)
    if hits:
        print("PARADO: gatilho por tag usa uma das tags novas:", *hits, sep="\n   ")
        return 1
    have = {(t.get("name") or "").lower() for t in a.tags(LOC)}
    for t in new - have:
        a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": t})
    done = bad = 0
    for r in todo:
        try:
            a.call("POST", SERVICES, f"/contacts/{r['id']}/tags", body={"tags": r["tags"]})
            done += 1
        except Exception as e:  # noqa: BLE001
            bad += 1
            print(f"   ✗ {r['id']}: {str(e)[:100]}")
    print(f"   ✓ {done} contatos" + (f" · {bad} falhas" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
