#!/usr/bin/env python3
"""Pool Palooza: inbound calls create a card in "1. Leads > New Lead" (Pedro 8/12).

Pool Palooza runs its own system (not V9). Its call flows only tag the caller ("TAG Orchestrator": Call FB / Call GBP /
Call AW branches) and the card is only made by "⚙️ Pool Service Lead Engine" for forms/ads, so callers never got a card
(203 callers in 60 days without one). Pedro: no new workflow, add the card step to one of theirs.

Change: in "TAG Orchestrator", after the tag step of each call branch: a Date/Time Formatter "Compare dates"
(contact's date added → now, in days) and an if/else "New contact?" (days < 1); only the "New contact" branch gets
the "Create Or Update Opportunity" step in 1. Leads > New Lead with "allow_backward": false, and the workflow's
allowMultipleOpportunity set to false, so a repeat caller who already has a card keeps it where it is (no duplicate,
never moved back). Nothing else in the flow changes.

Todd: card only for callers that are NEW contacts (created by that call), never for existing customers (most of
his customers have no tags, so tags can't tell them apart). The builder has no "date added" contact condition; the
UI-native way is the Date/Time Formatter "compare_dates" (type datetime) on {{contact.dateAdded}} vs current date,
whose output {{datetime_formatter.N.days}} is whole days, truncated (15.8 h → 0, 52.5 days → 52; tested 11/12), so
"< 1" = contact created in the last 24 h. ({{contact.date_added}} renders empty; {{contact.dateAdded}} is the ISO date.)

  python3 scripts/pal_call_cards.py test     # same steps in a ZZ TEST flow in the Test Snapshot (5 cases), cleaned up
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
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency, GHLError  # noqa: E402

LOC = "AjePy51fOb6BM1Kk2QQX"
TEST_LOC = "hmzX5j1dPhOQKX2dH4kf"  # Test Snapshot
FLOW = "TAG Orchestrator"
PIPE, NEW_LEAD = "N1zghlKOCTO2vpC41WMj", "cd6323fa-c1f4-4b6d-a746-05816f4b9bc7"
BRANCHES = {"Call FB": "Inbound Call - Facebook Ads", "Call GBP": "Inbound Call - Google Business Profile",
            "Call AW": "Inbound Call - Google Ads"}
SKIP_TAGS = {"spam", "dnd"}
BDIR = ROOT / "backup" / "pool-palooza"
FMT_NAME, GATE_NAME = "Days Since Contact Added", "New Contact?"
YES_NAME, NO_NAME = "New contact (added < 1 day)", "Existing contact"
NEST = ["inboundWebhookRequest", "sheet", "datetime_formatter", "custom_webhook", "array_functions", "ivr_gather",
        "ivr_connect_call", "custom_code", "ai_agent", "task-notification", "event"]
IS_OPS = ["contact_reply", "inboundWebhookRequest", "custom_webhook", "custom_code", "ai_agent", "contact_detail",
          "array_functions", "appointment", "service_booking", "rental_booking"]


def card_step(parent: str, prev: str, pipe: str, stage: str, source: str) -> dict:
    return {"id": str(uuid.uuid4()), "parent": parent, "order": 1, "parentKey": prev, "name": "Create Lead Card",
            "type": "create_opportunity",
            "attributes": {"type": "create_opportunity", "pipeline_id": pipe, "pipeline_stage_id": stage,
                           "opportunity_name": "{{contact.name}}", "opportunity_source": source, "monetary_value": "",
                           "allow_backward": False, "fields": []}}


def nid() -> str:
    return str(uuid.uuid4())


def gate(parent: str, prev: str, order: int, idx: int) -> tuple[dict, dict, dict, dict]:
    """Date/Time Formatter (days since the contact was added, stepIndex idx) → if/else days < 1.
    Returns (formatter, condition, yes branch, no branch); the caller hangs the card under the yes branch."""
    fmt, cond, yes, no = nid(), nid(), nid(), nid()
    f = {"id": fmt, "parent": parent, "parentKey": prev, "order": order, "name": FMT_NAME, "type": "datetime_formatter",
         "stepIndex": idx, "next": cond,
         "attributes": {"type": "datetime_formatter", "action": "compare_dates",
                        "compare": {"type": "datetime", "startDate": "{{contact.dateAdded}}",
                                    "startDateFormat": "YYYY-MM-DDTHH:mm:ss.SSZ", "endDate": "current_date",
                                    "endDateFormat": "YYYY-MM-DDTHH:mm:ss.SSZ"}}}
    condition = {"conditionType": "datetime_formatter", "conditionSubType": f"{idx}.days", "conditionOperator": "<",
                 "conditionValue": "1", "__conditionId": nid(), "ifElseNodeId": "", "__customFieldType__": "standard",
                 "isWait": False, "nestedDropdownTypes": NEST, "allowIsOperatorTypes": IS_OPS}
    c = {"id": cond, "parent": parent, "parentKey": fmt, "order": order + 1, "name": GATE_NAME, "type": "if_else",
         "cat": "conditions", "nodeType": "condition-node", "comments": [], "next": [yes, no],
         "attributes": {"currentRecipeType": "CUSTOM", "operator": "and", "if": True, "conditionName": GATE_NAME,
                        "version": 2, "noneBranchName": NO_NAME,
                        "branches": [{"id": yes, "name": YES_NAME, "operator": "and", "showErrors": False,
                                      "branchNameError": "Branch name cannot be empty!",
                                      "segments": [{"__segmentId": nid(), "operator": "and",
                                                    "conditions": [condition]}]}]}}
    y = {"id": yes, "parent": cond, "parentKey": cond, "order": order + 2, "name": YES_NAME, "type": "if_else",
         "cat": "conditions", "sibling": [no], "comments": [], "nodeType": "branch-yes",
         "attributes": {"if": False, "conditionName": "Condition", "operator": "and", "branches": []}}
    n = {"id": no, "parent": cond, "parentKey": cond, "order": order + 2, "name": NO_NAME, "type": "if_else",
         "cat": "conditions", "sibling": [yes], "comments": [], "nodeType": "branch-no", "attributes": {"else": True}}
    return f, c, y, n


def with_cards(tpl: list[dict], pipe: str = PIPE, stage: str = NEW_LEAD) -> tuple[list[dict], list[str]]:
    tpl = json.loads(json.dumps(tpl))
    by_id = {s["id"]: s for s in tpl}
    idx = max([s.get("stepIndex") or 0 for s in tpl if s.get("type") == "datetime_formatter"], default=0)
    done = []
    for br in [s for s in tpl if s.get("type") == "if_else" and s.get("name") in BRANCHES]:
        tag = by_id.get(br.get("next") if isinstance(br.get("next"), str) else "")
        if not tag or tag["type"] != "add_contact_tag":
            sys.exit(f"{br['name']}: first step is not the tag step, stopping")
        if tag.get("next"):
            nxt = by_id.get(tag["next"])
            if nxt and nxt["type"] == "datetime_formatter" and nxt.get("name") == FMT_NAME:
                continue  # already there
            if nxt and nxt["type"] == "create_opportunity":
                sys.exit(f"{br['name']}: old card step without the new-contact check — run pause first, stopping")
            sys.exit(f"{br['name']}: tag step already has a next step, stopping")
        idx += 1
        f, c, y, n = gate(br["id"], tag["id"], (tag.get("order") or 0) + 1, idx)
        step = card_step(y["id"], y["id"], pipe, stage, BRANCHES[br["name"]])
        step["order"] = 0
        tag["next"], y["next"] = f["id"], step["id"]
        tpl += [f, c, y, n, step]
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
    """Undo with_cards: drop the "Create Lead Card" steps and the new-contact check around them (formatter, if/else and
    its two branches); the tag step points to what came after (nothing)."""
    tpl = json.loads(json.dumps(tpl))
    cards = {s["id"] for s in tpl if s.get("type") == "create_opportunity" and s.get("name") == "Create Lead Card"}
    gates = {s["id"] for s in tpl if s.get("type") == "if_else" and s.get("name") == GATE_NAME
             and s.get("nodeType") == "condition-node"}
    gone = cards | gates | {s["id"] for s in tpl if s.get("parent") in gates and s.get("type") == "if_else"} \
        | {s["id"] for s in tpl if s.get("type") == "datetime_formatter" and s.get("name") == FMT_NAME}
    by_id = {s["id"]: s for s in tpl}
    for s in tpl:
        if s["id"] in gone or not isinstance(s.get("next"), str) or s["next"] not in gone:
            continue
        nxt = s["next"]
        while nxt in gone and isinstance(by_id[nxt].get("next"), str):
            nxt = by_id[nxt]["next"]
        if nxt in gone:
            s.pop("next")
        else:
            s["next"] = nxt
    out = [s for s in tpl if s["id"] not in gone]
    if any(r in gone for s in out for r in [s.get("parent"), s.get("parentKey")] if r):
        sys.exit("something still hangs off the removed steps — not saving")
    return out, len(cards)


TEST_TAGS = {"Call FB": "zz call fb", "Call GBP": "zz call gbp", "Call AW": "zz call aw"}
TEST_TAGGED = "zz call tagged"


def replica() -> list[dict]:
    """The Orchestrator's shape: one if/else, a branch per call line (has tag X) whose first step adds a tag."""
    cond, none = nid(), nid()
    names = list(TEST_TAGS)
    ids = {b: nid() for b in names}
    tpl = [{"id": cond, "order": 0, "name": "Line", "type": "if_else", "cat": "conditions", "nodeType": "condition-node",
            "comments": [], "next": [*ids.values(), none],
            "attributes": {"currentRecipeType": "CUSTOM", "operator": "and", "if": True, "conditionName": "Line",
                           "version": 2, "noneBranchName": "None",
                           "branches": [{"id": ids[b], "name": b, "operator": "and", "showErrors": False,
                                         "branchNameError": "Branch name cannot be empty!",
                                         "segments": [{"__segmentId": nid(), "operator": "and", "conditions": [
                                             {"conditionType": "contact_detail", "conditionSubType": "tags",
                                              "conditionOperator": "index-of-true", "conditionValue": [TEST_TAGS[b]],
                                              "__conditionId": nid(), "ifElseNodeId": "",
                                              "__customFieldType__": "standard", "isWait": False,
                                              "nestedDropdownTypes": NEST, "allowIsOperatorTypes": IS_OPS}]}]}
                                        for b in names]}}]
    for b in names:
        tag = nid()
        tpl += [{"id": ids[b], "parent": cond, "parentKey": cond, "order": 1, "name": b, "type": "if_else",
                 "cat": "conditions", "next": tag, "sibling": [i for i in [*ids.values(), none] if i != ids[b]],
                 "comments": [], "nodeType": "branch-yes",
                 "attributes": {"if": False, "conditionName": "Condition", "operator": "and", "branches": []}},
                {"id": tag, "parent": ids[b], "parentKey": ids[b], "order": 2, "name": "Add Tag",
                 "type": "add_contact_tag", "attributes": {"type": "add_contact_tag", "tags": [TEST_TAGGED]}}]
    tpl.append({"id": none, "parent": cond, "parentKey": cond, "order": 1, "name": "None", "type": "if_else",
                "cat": "conditions", "sibling": list(ids.values()), "comments": [], "nodeType": "branch-no",
                "attributes": {"else": True}})
    return tpl


def old_contact(a: Agency) -> dict:
    """An existing Test Snapshot contact added 2+ days ago, without a card and without a real phone (no phone or a
    fake 555 one), for the "existing customer" case. The flow only tags and makes cards: nothing is sent."""
    r = a.call("POST", SERVICES, "/contacts/search", body={"locationId": TEST_LOC, "pageLimit": 50, "page": 1,
                                                          "sort": [{"field": "date_added", "direction": "asc"}]})
    for c in r.get("contacts", []):
        if c["dateAdded"] / 1000 > time.time() - 2 * 86400 or (c.get("phone") and not (c["phone"].startswith("+1") and c["phone"][5:8] == "555")):
            continue
        if not a.call("GET", SERVICES, "/opportunities/search",
                      params={"location_id": TEST_LOC, "contact_id": c["id"]}).get("opportunities"):
            return c
    sys.exit("no old contact without card/real phone in the Test Snapshot for the existing-customer case")


def test(a: Agency) -> int:
    pipe = a.pipelines(TEST_LOC)[0]
    st = pipe["stages"]
    names = {s["id"]: s["name"] for s in st}
    tpl, done = with_cards(replica(), pipe["id"], st[0]["id"])
    res = a.call("POST", BACKEND, f"/workflow/{TEST_LOC}", body={"name": "ZZ TEST call card", "status": "draft"})
    wid = res.get("id") or res.get("_id")
    stamp, bad, made, old, old_tags = int(time.time()), 0, {}, None, []
    try:
        live = put(a, TEST_LOC, wid, a.workflow(TEST_LOC, wid), tpl, "published")
        types = [s["type"] for s in live["workflowData"]["templates"]]
        print(f"   ZZ TEST flow {live['status']}, allowMultipleOpportunity={live.get('allowMultipleOpportunity')}, "
              f"{types.count('datetime_formatter')} formatters, {types.count('create_opportunity')} card steps "
              f"under \"{YES_NAME}\" ({', '.join(done)})")
        cases = [("new caller", "Call GBP"), ("new caller AW", "Call AW"), ("card further on", "Call GBP"),
                 ("lost card", "Call GBP")]
        for case, br in cases:
            cid = a.call("POST", SERVICES, "/contacts/", body={
                "locationId": TEST_LOC, "firstName": "ZZ Test", "lastName": f"{case} {stamp}",
                "tags": [TEST_TAGS[br]]})["contact"]["id"]
            made[case] = cid
            if case in ("card further on", "lost card"):
                a.call("POST", SERVICES, "/opportunities/", body={
                    "locationId": TEST_LOC, "pipelineId": pipe["id"], "pipelineStageId": st[2]["id"], "contactId": cid,
                    "name": f"ZZ {case}", "status": "lost" if case == "lost card" else "open"})
        old = old_contact(a)
        old_tags = old.get("tags") or []
        a.call("POST", SERVICES, f"/contacts/{old['id']}/tags", body={"tags": [TEST_TAGS["Call GBP"]]})
        print(f"   existing contact: {old['id']} added {time.strftime('%Y-%m-%d', time.gmtime(old['dateAdded'] / 1000))}")
        time.sleep(5)
        for cid in [*made.values(), old["id"]]:
            a.call("POST", SERVICES, f"/contacts/{cid}/workflow/{wid}", body={})
        time.sleep(45)
        want = {"new caller": [(st[0]["id"], "open")], "new caller AW": [(st[0]["id"], "open")],
                "card further on": [(st[2]["id"], "open")], "lost card": [(st[2]["id"], "lost")],
                "existing customer": []}
        for case, cid in [*made.items(), ("existing customer", old["id"])]:
            ops = a.call("GET", SERVICES, "/opportunities/search", params={"location_id": TEST_LOC, "contact_id": cid}).get("opportunities", [])
            got = [(o["pipelineStageId"], o["status"]) for o in ops]
            tags = a.call("GET", SERVICES, f"/contacts/{cid}")["contact"].get("tags") or []
            ok = got == want[case] and TEST_TAGGED in tags  # tag step ran → the branch was reached
            bad += not ok
            print(f"   {'✓' if ok else '✗'} {case:17}: {[(names.get(s, s), x) for s, x in got]}"
                  f"{'' if TEST_TAGGED in tags else ' (branch not reached)'}")
    finally:
        for cid in made.values():
            for o in a.call("GET", SERVICES, "/opportunities/search", params={"location_id": TEST_LOC, "contact_id": cid}).get("opportunities", []):
                a.call("DELETE", SERVICES, f"/opportunities/{o['id']}")
            a.call("DELETE", SERVICES, f"/contacts/{cid}")
        if old:  # it had no card before: anything there now came from the test
            for o in a.call("GET", SERVICES, "/opportunities/search", params={"location_id": TEST_LOC, "contact_id": old["id"]}).get("opportunities", []):
                a.call("DELETE", SERVICES, f"/opportunities/{o['id']}")
            extra = [t for t in (TEST_TAGS["Call GBP"], TEST_TAGGED) if t not in old_tags]
            a.call("DELETE", SERVICES, f"/contacts/{old['id']}/tags", body={"tags": extra})
        live = a.workflow(TEST_LOC, wid)
        if live.get("status") == "published":
            put(a, TEST_LOC, wid, live, live["workflowData"]["templates"], "draft")
        a.call("DELETE", BACKEND, f"/workflow/{TEST_LOC}/{wid}")
        for t in a.tags(TEST_LOC):
            if t["name"] in {*TEST_TAGS.values(), TEST_TAGGED}:
                try:
                    a.call("DELETE", SERVICES, f"/locations/{TEST_LOC}/tags/{t['id']}")
                except GHLError:  # tag listing lags behind: already gone
                    pass
        print("   cleaned up (contacts, cards, test tags, ZZ TEST flow)")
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
    print(f"   {FLOW} ({live['status']}): new-contact check + card step added to {done or 'nothing (already there)'}; "
          f"allowMultipleOpportunity {live.get('allowMultipleOpportunity')} → False; "
          f"{len(live['workflowData']['templates'])} → {len(tpl)} steps")
    for f in [x for x in tpl if x.get("name") == FMT_NAME]:
        br = next(x["name"] for x in tpl if x["id"] == f["parent"])
        cond = next(x for x in tpl if x.get("parentKey") == f["id"] and x.get("nodeType") == "condition-node")
        c = cond["attributes"]["branches"][0]["segments"][0]["conditions"][0]
        card = next(x for x in tpl if x.get("parent") == cond["next"][0] and x["type"] == "create_opportunity")
        print(f"     {br}: Add Tag → {FMT_NAME} (datetime_formatter #{f['stepIndex']}) → if {c['conditionSubType']} "
              f"{c['conditionOperator']} {c['conditionValue']} → {card['name']} ({card['attributes']['opportunity_source']}); "
              f"else nothing")
    if args.mode == "apply" and done:
        BDIR.mkdir(parents=True, exist_ok=True)
        (BDIR / f"workflow-{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live))
        got = put(a, LOC, wid, live, tpl)
        n = sum(1 for s in got["workflowData"]["templates"] if s["type"] == "create_opportunity")
        g = sum(1 for s in got["workflowData"]["templates"] if s.get("name") == GATE_NAME)
        print(f"   {'✓' if n == g == len(BRANCHES) and got['status'] == live['status'] else '✗ CHECK'} {got['status']}, "
              f"{n} card steps, {g} new-contact checks, allowMultipleOpportunity={got.get('allowMultipleOpportunity')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
