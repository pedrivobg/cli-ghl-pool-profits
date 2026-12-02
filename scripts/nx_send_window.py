#!/usr/bin/env python3
"""NorTex: automated texts only Mon–Fri 8am–8pm and Sat–Sun 9am–5pm, account time zone (Frank, ClickUp chat 2/12).

    python3 scripts/nx_send_window.py                 # plan (published workflows)
    python3 scripts/nx_send_window.py --apply
    python3 scripts/nx_send_window.py --test          # ZZ TEST workflow + contact, runtime check, deletes both

GHL send windows (wait step / workflow setting) take one time range for all chosen days, so before every client text
goes a guard: if/else "Texting hours?" → "Mon-Fri 8am-8pm" (weekday, 08:00 ≤ now < 20:00) or "Sat-Sun 9am-5pm"
(weekend, 09:00 ≤ now < 17:00) → Go To the text; else "Closed" → wait for the next 9am–5pm window (every day; inside
both ranges) → the text and the rest of the chain. Texts already behind a wait whose window sits inside 9–5 are left
alone (Review Request NPS text, Won Stage). Idempotent (guard name); GET + backup before every PUT; goto that pointed
at a text now points at its guard.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
import uuid

from _common import ROOT, load_dotenv
from pp_ivr import IS_OPS, NEST
from pp_review_fix import read

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency, GHLError

LOC = "k6nDPHktS2PySJoJuwpG"
GUARD = "Texting hours?"
WAIT = "Wait for texting hours (9am-5pm)"
OPEN = (("Mon-Fri 8am-8pm", "weekday", "800", "2000"), ("Sat-Sun 9am-5pm", "weekend", "900", "1700"))
WINDOW = {"condition": "when", "days": [0, 1, 2, 3, 4, 5, 6], "start": "09:00", "end": "17:00"}
BDIR = ROOT / "backup" / "nortex-pools"


def nid() -> str:
    return str(uuid.uuid4())


def cond(sub: str, op: str, value: str) -> dict:
    return {"conditionType": "date_time", "conditionSubType": sub, "conditionOperator": op, "conditionValue": value,
            "__conditionId": nid(), "ifElseNodeId": "", "__customFieldType__": "standard", "isWait": False,
            "nestedDropdownTypes": NEST, "allowIsOperatorTypes": IS_OPS}


def is_text(s: dict) -> bool:
    return s["type"] == "sms" or (s["type"] == "review_request" and (s.get("attributes") or {}).get("review_type") == "sms")


def covered(tpl: list[dict], s: dict) -> bool:
    prev = next((x for x in tpl if x["id"] == s.get("parentKey")), None)
    if prev is None:
        return False
    if prev.get("name") == WAIT:
        return True
    win = (prev.get("attributes") or {}).get("window") if prev["type"] == "wait" else None
    return bool(win and win.get("days") and win["start"] >= "09:00" and win["end"] <= "17:00")


def guard(tpl: list[dict], target: dict) -> None:
    """Insert the guard right before `target` (moves target and the rest of its chain into the Closed branch)."""
    by = {s["id"]: s for s in tpl}
    pk, par, order = target.get("parentKey"), target.get("parent"), target.get("order", 0)
    head, closed, wait = nid(), nid(), nid()
    opens = [(nid(), nid(), *o) for o in OPEN]  # (branch id, goto id, name, day, start, end)
    node = {"id": head, "order": order, "name": GUARD, "type": "if_else", "cat": "conditions", "comments": [],
            "nodeType": "condition-node", "next": [b for b, *_ in opens] + [closed],
            "attributes": {"currentRecipeType": "CUSTOM", "operator": "and", "if": True, "conditionName": GUARD,
                           "version": 2, "noneBranchName": "Closed",
                           "branches": [{"id": b, "name": name, "operator": "and", "showErrors": False,
                                         "branchNameError": "Branch name cannot be empty!",
                                         "segments": [{"__segmentId": nid(), "operator": "and", "conditions": [
                                             cond("day_week", "==", day), cond("quarter_hour", ">=", start),
                                             cond("quarter_hour", "<", end)]}]}
                                        for b, _, name, day, start, end in opens]}}
    if par:
        node["parent"] = par
    if pk:
        node["parentKey"] = pk
    ids = [b for b, *_ in opens] + [closed]
    new = [node]
    for b, g, name, *_ in opens:
        new.append({"id": b, "name": name, "type": "if_else", "parent": head, "parentKey": head, "cat": "conditions",
                    "comments": [], "nodeType": "branch-yes", "sibling": [i for i in ids if i != b], "order": order + 1,
                    "next": g, "attributes": {"if": False, "conditionName": GUARD, "operator": "and", "branches": []}})
        new.append({"id": g, "name": "Go to text", "type": "goto", "parent": b, "parentKey": b, "order": order + 2,
                    "attributes": {"targetNodeId": target["id"], "type": "goto"}})
    new.append({"id": closed, "name": "Closed", "type": "if_else", "parent": head, "parentKey": head,
                "cat": "conditions", "comments": [], "nodeType": "branch-no", "sibling": [b for b, *_ in opens],
                "order": order + 1, "next": wait, "attributes": {"else": True}})
    new.append({"id": wait, "name": WAIT, "type": "wait", "cat": "", "parent": closed, "parentKey": closed,
                "order": order + 2, "next": target["id"],
                "attributes": {"type": "time", "startAfter": {"type": "minutes", "value": 1, "when": "after"},
                               "name": WAIT, "cat": "", "isHybridAction": True, "hybridActionType": "wait",
                               "convertToMultipath": False, "transitions": [], "timePeriodInputMode": "standard",
                               "unitInputMode": "standard", "window": copy.deepcopy(WINDOW),
                               "windowCondition": {"field": "", "operator": "", "value": ""}}})
    if pk:
        prev = by[pk]
        if isinstance(prev.get("next"), list):
            raise SystemExit(f"{target.get('name')}: anterior é multi-path")
        prev["next"] = head
    for s in tpl:  # gotos that jumped to the text now go through the guard
        if s["type"] == "goto" and (s.get("attributes") or {}).get("targetNodeId") == target["id"]:
            s["attributes"]["targetNodeId"] = head
    s, n = target, order + 3
    while s is not None:  # the text and the rest of its chain now live in the Closed branch
        if s.get("parent") == par or s is target:
            s["parent"] = closed
        s["order"] = n
        nxt = s.get("next")
        s = by.get(nxt) if isinstance(nxt, str) else None
        n += 1
    target["parentKey"] = wait
    tpl[tpl.index(target):tpl.index(target)] = new


def plan(tpl: list[dict]) -> tuple[list[dict], list[str]]:
    out = json.loads(json.dumps(tpl))
    notes = []
    for s in [x for x in out if is_text(x)]:
        if covered(out, s):
            continue
        guard(out, s)
        notes.append(s.get("name") or s["type"])
    return out, notes


def check(tpl: list[dict]) -> list[str]:
    """Every id referenced exists; every text is guarded or covered."""
    ids = {s["id"] for s in tpl}
    bad = []
    for s in tpl:
        for k in ("parent", "parentKey"):
            if s.get(k) and s[k] not in ids:
                bad.append(f"{s.get('name')}: {k} órfão")
        nxt = s.get("next")
        for n in nxt if isinstance(nxt, list) else [nxt] if nxt else []:
            if n not in ids:
                bad.append(f"{s.get('name')}: next órfão")
        if s["type"] == "goto" and s["attributes"].get("targetNodeId") not in ids:
            bad.append(f"{s.get('name')}: goto órfão")
        if is_text(s) and not covered(tpl, s):
            bad.append(f"{s.get('name')}: sem guarda")
    return bad


def put(a: Agency, live: dict, tpl: list[dict], status: str | None = None) -> None:
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{live['id']}", body={
        "name": live["name"], "version": live.get("version", 1), "status": status or live["status"],
        "parentId": live.get("parentId"), "workflowData": {"templates": tpl}})


def run_test(a: Agency) -> int:
    """Runtime check of the guard (open path now, closed path with the wait window forced open), with a tag step in
    place of the text so nothing is sent."""
    tag_in, tag_out = "zz-test-window-in", "zz-test-window-out"
    for t in (tag_in, tag_out):
        try:
            a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": t})
        except GHLError as e:
            if e.status != 409:  # 409 = already there
                raise
    res = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": "ZZ TEST texting hours", "status": "draft"})
    wid = res.get("id") or res.get("_id")
    cid = None
    try:
        mark = {"id": nid(), "name": "Mark sent", "type": "add_contact_tag", "order": 0,
                "attributes": {"type": "add_contact_tag", "tags": [tag_out]}}
        tpl = [mark]
        guard(tpl, tpl[0])  # plan() skips non-texts: guard the tag step directly
        a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body={
            "workflowId": wid, "workflow_id": wid, "location_id": LOC, "type": "contact_tag", "name": "ZZ tag",
            "masterType": "highlevel", "targetActionId": tpl[0]["id"],
            "actions": [{"workflow_id": wid, "type": "add_to_workflow"}],
            "conditions": [{"field": "tagsAdded", "operator": "index-of-true", "value": tag_in, "title": "Tag Added",
                            "type": "select", "id": "tag-added"}]})
        live = read(a, LOC, wid)
        live["id"] = wid
        put(a, live, tpl, "published")
        time.sleep(4)
        got = read(a, LOC, wid)["workflowData"]["templates"]
        print("   readback:", len(got), "passos;", check(got) or "estrutura ok")
        now = time.strftime("%a %H:%M", time.localtime())
        c = a.call("POST", SERVICES, "/contacts/", body={"locationId": LOC, "firstName": "ZZ TEST", "lastName": "Window",
                                                          "email": f"zz-test-window-{int(time.time())}@example.com"})
        cid = (c.get("contact") or c)["id"]
        a.call("POST", SERVICES, f"/contacts/{cid}/tags", body={"tags": [tag_in]})
        print(f"   contato {cid} marcado ({now} UTC); esperando o fluxo…")
        ok = False
        for _ in range(12):
            time.sleep(15)
            tags = (a.call("GET", SERVICES, f"/contacts/{cid}").get("contact") or {}).get("tags", [])
            if tag_out in tags:
                ok = True
                break
        print("   ", "✓ chegou ao passo final" if ok else "✗ não chegou ao passo final em 3 min")
        return 0 if ok else 1
    finally:
        if cid:
            a.call("DELETE", SERVICES, f"/contacts/{cid}")
        a.call("DELETE", BACKEND, f"/workflow/{LOC}/{wid}")
        print("   apagados: contato e workflow ZZ TEST")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--test", action="store_true")
    p.add_argument("--closed", action="store_true", help="with --test: open ranges that never match + wait window "
                                                         "open all day, so the Closed path is the one exercised")
    p.add_argument("--only", action="append", default=[])
    args = p.parse_args()
    load_dotenv()
    a = Agency()
    if not a.location(LOC)["name"].upper().startswith("NORTEX"):
        sys.exit("sub-conta errada")
    if args.test:
        if args.closed:
            global OPEN
            OPEN = (("Mon-Fri 8am-8pm", "weekday", "2359", "2359"), ("Sat-Sun 9am-5pm", "weekend", "2359", "2359"))
            WINDOW.update(start="00:00", end="23:59")
        return run_test(a)
    rc = 0
    for w in a.workflows(LOC):
        if w.get("status") != "published" or (args.only and w["name"] not in args.only):
            continue
        live = read(a, LOC, w["id"])
        live["id"] = w["id"]
        tpl, notes = plan(live["workflowData"]["templates"])
        if not notes:
            continue
        bad = check(tpl)
        print(f"   {w['name']}: guarda antes de {', '.join(notes)}" + (f"  ✗ {bad}" if bad else ""))
        if not args.apply or bad:
            rc |= bool(bad)
            continue
        BDIR.mkdir(parents=True, exist_ok=True)
        (BDIR / f"workflow-{w['id']}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live))
        put(a, live, tpl)
        time.sleep(3)
        got = read(a, LOC, w["id"])
        first = next(s for s in got["workflowData"]["templates"] if not s.get("parentKey"))
        for tr in a.triggers(LOC, w["id"]):  # a trigger that started at the text starts at its guard now
            if not tr.get("deleted") and tr.get("targetActionId") in {s["id"] for s in tpl if is_text(s)}:
                (BDIR / f"trigger-{tr['id']}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(tr))
                a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{tr['id']}", body={**tr, "targetActionId": first["id"]})
        bad = check(got["workflowData"]["templates"])
        ok = not bad and got["status"] == "published"
        print(f"      {'✓' if ok else '✗ VERIFICAR'} {got['status']} · {len(got['workflowData']['templates'])} passos {bad or ''}")
        rc |= not ok
    return rc


if __name__ == "__main__":
    sys.exit(main())
