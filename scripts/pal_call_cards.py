#!/usr/bin/env python3
"""Pool Palooza: inbound calls create a card in "1. Leads > New Lead" (Pedro 8/12).

Pool Palooza runs its own system (not V9). Its call flows only tag the caller ("TAG Orchestrator": Call FB / Call GBP /
Call AW branches) and the card is only made by "⚙️ Pool Service Lead Engine" for forms/ads, so callers never got a card
(203 callers in 60 days without one). Pedro: no new workflow, add the card step to one of theirs.

Change: in "TAG Orchestrator", after the tag step of each call branch, one "Create Or Update Opportunity" step in
1. Leads > New Lead with "allow_backward": false, and the workflow's allowMultipleOpportunity set to false, so a repeat
caller who already has a card keeps it where it is (no duplicate, never moved back). Nothing else in the flow changes.

  python3 scripts/pal_call_cards.py test     # same step in a ZZ TEST flow in the Test Snapshot (3 cases), cleaned up
  python3 scripts/pal_call_cards.py plan     # what would change in Pool Palooza
  python3 scripts/pal_call_cards.py apply    # GET + backup + PUT the Orchestrator
  python3 scripts/pal_call_cards.py retro [--days 60] [--apply]   # cards for callers left without one
  python3 scripts/pal_call_cards.py pause    # take the card steps back out (Todd 8/12), backup first
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import uuid

from _common import ROOT, load_dotenv

load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency  # noqa: E402

LOC = "AjePy51fOb6BM1Kk2QQX"
TEST_LOC = "hmzX5j1dPhOQKX2dH4kf"  # Test Snapshot
FLOW = "TAG Orchestrator"
PIPE, NEW_LEAD = "N1zghlKOCTO2vpC41WMj", "cd6323fa-c1f4-4b6d-a746-05816f4b9bc7"
BRANCHES = {"Call FB": "Inbound Call - Facebook Ads", "Call GBP": "Inbound Call - Google Business Profile",
            "Call AW": "Inbound Call - Google Ads"}
SKIP_TAGS = {"spam", "dnd"}
BDIR = ROOT / "backup" / "pool-palooza"


def card_step(parent: str, prev: str, pipe: str, stage: str, source: str) -> dict:
    return {"id": str(uuid.uuid4()), "parent": parent, "order": 1, "parentKey": prev, "name": "Create Lead Card",
            "type": "create_opportunity",
            "attributes": {"type": "create_opportunity", "pipeline_id": pipe, "pipeline_stage_id": stage,
                           "opportunity_name": "{{contact.name}}", "opportunity_source": source, "monetary_value": "",
                           "allow_backward": False, "fields": []}}


def with_cards(tpl: list[dict], pipe: str = PIPE, stage: str = NEW_LEAD) -> tuple[list[dict], list[str]]:
    tpl = json.loads(json.dumps(tpl))
    by_id = {s["id"]: s for s in tpl}
    done = []
    for br in [s for s in tpl if s.get("type") == "if_else" and s.get("name") in BRANCHES]:
        tag = by_id.get(br.get("next") if isinstance(br.get("next"), str) else "")
        if not tag or tag["type"] != "add_contact_tag":
            sys.exit(f"{br['name']}: first step is not the tag step, stopping")
        if tag.get("next"):
            nxt = by_id.get(tag["next"])
            if nxt and nxt["type"] == "create_opportunity":
                continue  # already there
            sys.exit(f"{br['name']}: tag step already has a next step, stopping")
        step = card_step(br["id"], tag["id"], pipe, stage, BRANCHES[br["name"]])
        tag["next"] = step["id"]
        tpl.append(step)
        done.append(br["name"])
    return tpl, done


def put(a: Agency, loc: str, wid: str, live: dict, tpl: list[dict], status: str | None = None,
        amo: bool = False) -> dict:
    a.call("PUT", BACKEND, f"/workflow/{loc}/{wid}", body={
        "name": live["name"], "version": live.get("version", 1), "status": status or live["status"],
        "parentId": live.get("parentId"), "allowMultipleOpportunity": amo, "workflowData": {"templates": tpl}})
    time.sleep(2)
    return a.workflow(loc, wid)


def without_cards(tpl: list[dict]) -> tuple[list[dict], int]:
    """Undo with_cards: drop the "Create Lead Card" steps, the tag step points to what came after (nothing)."""
    tpl = json.loads(json.dumps(tpl))
    cards = {s["id"]: s for s in tpl if s.get("type") == "create_opportunity" and s.get("name") == "Create Lead Card"}
    for s in tpl:
        if isinstance(s.get("next"), str) and s["next"] in cards:
            nxt = cards[s["next"]].get("next")
            if nxt:
                s["next"] = nxt
            else:
                s.pop("next")
    return [s for s in tpl if s["id"] not in cards], len(cards)


def test(a: Agency) -> int:
    pipe = a.pipelines(TEST_LOC)[0]
    st = pipe["stages"]
    step = card_step("", "", pipe["id"], st[0]["id"], BRANCHES["Call GBP"])
    step.pop("parent"), step.pop("parentKey")
    step["order"] = 0
    res = a.call("POST", BACKEND, f"/workflow/{TEST_LOC}", body={"name": "ZZ TEST call card", "status": "draft"})
    wid = res.get("id") or res.get("_id")
    live = a.workflow(TEST_LOC, wid)
    live = put(a, TEST_LOC, wid, live, [step], "published")
    print(f"   ZZ TEST flow {live['status']}, allowMultipleOpportunity={live.get('allowMultipleOpportunity')}")
    stamp, bad, made = int(time.time()), 0, {}
    try:
        for case in ("new caller", "card further on", "lost card"):
            cid = a.call("POST", SERVICES, "/contacts/", body={"locationId": TEST_LOC, "firstName": "ZZ Test",
                                                               "lastName": f"{case} {stamp}"})["contact"]["id"]
            made[case] = cid
            if case != "new caller":
                o = a.call("POST", SERVICES, "/opportunities/", body={
                    "locationId": TEST_LOC, "pipelineId": pipe["id"], "pipelineStageId": st[2]["id"], "contactId": cid,
                    "name": f"ZZ {case}", "status": "lost" if case == "lost card" else "open"})
        time.sleep(3)
        for cid in made.values():
            a.call("POST", SERVICES, f"/contacts/{cid}/workflow/{wid}", body={})
        time.sleep(40)
        for case, cid in made.items():
            ops = a.call("GET", SERVICES, "/opportunities/search", params={"location_id": TEST_LOC, "contact_id": cid}).get("opportunities", [])
            got = [(o["pipelineStageId"], o["status"]) for o in ops]
            want = {"new caller": [(st[0]["id"], "open")], "card further on": [(st[2]["id"], "open")],
                    "lost card": [(st[2]["id"], "lost")]}[case]
            ok = got == want
            bad += not ok
            names = {s["id"]: s["name"] for s in st}
            print(f"   {'✓' if ok else '✗'} {case:16}: {[(names.get(s, s), x) for s, x in got]}")
    finally:
        for cid in made.values():
            for o in a.call("GET", SERVICES, "/opportunities/search", params={"location_id": TEST_LOC, "contact_id": cid}).get("opportunities", []):
                a.call("DELETE", SERVICES, f"/opportunities/{o['id']}")
            a.call("DELETE", SERVICES, f"/contacts/{cid}")
        live = a.workflow(TEST_LOC, wid)
        put(a, TEST_LOC, wid, live, live["workflowData"]["templates"], "draft")
        a.call("DELETE", BACKEND, f"/workflow/{TEST_LOC}/{wid}")
        print("   cleaned up (contacts, cards, ZZ TEST flow)")
    return 1 if bad else 0


def callers(a: Agency, days: int) -> list[dict]:
    now, out, page = time.time(), [], 1
    while page <= 20:
        r = a.call("POST", SERVICES, "/contacts/search", body={
            "locationId": LOC, "pageLimit": 100, "page": page, "sort": [{"field": "date_added", "direction": "desc"}],
            "filters": [{"field": "tags", "operator": "contains", "value": ["incoming call"]}]})
        cs = r.get("contacts", [])
        out += [c for c in cs if c["dateAdded"] / 1000 >= now - days * 86400]
        if len(cs) < 100 or cs[-1]["dateAdded"] / 1000 < now - days * 86400:
            break
        page += 1
    return out


def source(tags: set[str]) -> str:
    if "facebook" in tags or "inbound call: facebook ads" in tags:
        return BRANCHES["Call FB"]
    if "adwords" in tags or "adwords call" in tags:
        return BRANCHES["Call AW"]
    return BRANCHES["Call GBP"]


def retro(a: Agency, days: int, apply: bool) -> int:
    todo, skipped = [], 0
    for c in callers(a, days):
        tags = {t.lower() for t in c.get("tags") or []}
        if tags & SKIP_TAGS:
            skipped += 1
            continue
        ops = a.call("GET", SERVICES, "/opportunities/search", params={"location_id": LOC, "contact_id": c["id"], "limit": 5}).get("opportunities", [])
        if ops:
            continue
        name = " ".join(x for x in (c.get("firstName"), c.get("lastName")) if x) or c.get("phone") or "Caller"
        todo.append({"contactId": c["id"], "name": name, "source": source(tags),
                     "added": time.strftime("%Y-%m-%d", time.gmtime(c["dateAdded"] / 1000))})
    print(f"   {len(todo)} callers without a card in {days} days ({skipped} spam/DND left out)")
    if not apply:
        for t in todo[:10]:
            print(f"     {t['added']} {t['name']} · {t['source']}")
        return 0
    BDIR.mkdir(parents=True, exist_ok=True)
    log = BDIR / f"retro-call-cards-{time.strftime('%Y%m%d-%H%M%S')}.json"
    made = []
    for t in todo:
        o = a.call("POST", SERVICES, "/opportunities/", body={
            "locationId": LOC, "pipelineId": PIPE, "pipelineStageId": NEW_LEAD, "contactId": t["contactId"],
            "name": t["name"], "status": "open", "source": t["source"]})
        made.append({**t, "opportunityId": (o.get("opportunity") or o).get("id")})
        log.write_text(json.dumps(made, indent=1))
    print(f"   created {len(made)} cards (ids in {log.relative_to(ROOT)})")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["test", "plan", "apply", "retro", "pause"])
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    a = Agency()
    if args.mode == "test":
        return test(a)
    if args.mode == "retro":
        return retro(a, args.days, args.apply)
    if not a.location(LOC)["name"].startswith("Pool Palooza"):
        sys.exit("wrong sub-account")
    wid = {w["name"]: w["id"] for w in a.workflows(LOC)}[FLOW]
    live = a.workflow(LOC, wid)
    if args.mode == "pause":  # Todd 8/12: card step off until he decides (allowMultipleOpportunity back to True)
        tpl, n = without_cards(live["workflowData"]["templates"])
        if not n:
            print("   no card steps, nothing to do")
            return 0
        BDIR.mkdir(parents=True, exist_ok=True)
        (BDIR / f"workflow-{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live))
        got = put(a, LOC, wid, live, tpl, amo=True)
        left = sum(1 for s in got["workflowData"]["templates"] if s["type"] == "create_opportunity")
        print(f"   {'✓' if not left and got['status'] == live['status'] else '✗ CHECK'} removed {n} card steps, "
              f"{got['status']}, {len(got['workflowData']['templates'])} steps, "
              f"allowMultipleOpportunity={got.get('allowMultipleOpportunity')}")
        return 0
    tpl, done = with_cards(live["workflowData"]["templates"])
    print(f"   {FLOW} ({live['status']}): card step added to {done or 'nothing (already there)'}; "
          f"allowMultipleOpportunity {live.get('allowMultipleOpportunity')} → False")
    if args.mode == "apply" and done:
        BDIR.mkdir(parents=True, exist_ok=True)
        (BDIR / f"workflow-{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live))
        got = put(a, LOC, wid, live, tpl)
        n = sum(1 for s in got["workflowData"]["templates"] if s["type"] == "create_opportunity")
        print(f"   {'✓' if n == len(BRANCHES) and got['status'] == live['status'] else '✗ CHECK'} {got['status']}, "
              f"{n} card steps, allowMultipleOpportunity={got.get('allowMultipleOpportunity')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
