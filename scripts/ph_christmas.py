#!/usr/bin/env python3
"""Poolheads: Christmas week 2026 call routing + text (Felipe via Frank, Basecamp 10626550264, 21/12).

    python3 scripts/ph_christmas.py plan
    python3 scripts/ph_christmas.py on        # insert the XM26 branches (GET + backup first)
    python3 scripts/ph_christmas.py notest    # drop only the "XM26 ZZ TEST" branches
    python3 scripts/ph_christmas.py off       # remove everything named "XM26" (when they are back)

Same mechanics as ph_thanksgiving.py (tested at Thanksgiving; month counts from 0 → December = "11"). Account time zone
America/Chicago. Felipe: phones ring only Mon 12/21 and Tue 12/22 9am-12pm, closed Wed 12/23 → Sun 12/27, text outside
those hours saying they are off for Christmas week.
- "Business Hours Call Routing" (IVR): right after "Recording notice" an if/else "XM26 Christmas week": Mon 12/21 from
  12:00, Tue 12/22 before 9:00 or from 12:00, Wed 12/23 … Sun 12/27 all day, ZZ TEST tag → tag "missed call" → holiday
  voicemail; else → the existing "Check Business Hours" chain, unchanged.
- "Missed New Lead - Initial SMS Follow-up" and "After Hours Message": the same branches first → holiday text only;
  else → existing chain.
"""
from __future__ import annotations

import copy
import json
import sys
import time

from ph_thanksgiving import AFTER, BDIR, IVR, LOC, MISSED, TEST_TAG, cond, ifelse, nid, save  # noqa: F401
from cli_anything.gohighlevel.utils.agency import Agency  # noqa: E402

P = "XM26"
TEST_TAG = "zz xm test"
VM_TEXT = ("Thank you for calling Poolheads! Our office is currently closed for the Christmas holidays. Please leave your "
           "name, phone number, and a brief message, and we'll get back to you as soon as we return. Merry Christmas!")
SMS_TEXT = ("Thank you for contacting Poolheads! Our team is off for Christmas week, so we can't answer right now. "
            "We'll get back to you as soon as we return. Merry Christmas!")


def day(d: str) -> list:
    return [cond("date_time", "month", "==", "11"), cond("date_time", "day_month", "==", d)]


def branches() -> list:
    br = [(f"{P} Mon 12/21 after 12pm", day("21") + [cond("date_time", "quarter_hour", ">=", "1200")]),
          (f"{P} Tue 12/22 before 9am", day("22") + [cond("date_time", "quarter_hour", "<", "900")]),
          (f"{P} Tue 12/22 after 12pm", day("22") + [cond("date_time", "quarter_hour", ">=", "1200")])]
    br += [(f"{P} {n} 12/{d} closed", day(d)) for n, d in (("Wed", "23"), ("Thu", "24"), ("Fri", "25"),
                                                           ("Sat", "26"), ("Sun", "27"))]
    br.append((f"{P} ZZ TEST", [cond("contact_detail", "tags", "index-of-true", [TEST_TAG])]))
    return br


def mine(t: dict) -> bool:
    return (t.get("name") or "").startswith(P)


def on_ivr(tpl: list) -> list:
    if any(mine(t) for t in tpl):
        raise SystemExit(f"IVR already has {P} nodes")
    notice = next(t for t in tpl if t["type"] == "ivr_say" and not t.get("parent"))
    first = next(t for t in tpl if t["id"] == notice["next"])
    reg_vm = next(t for t in tpl if t["type"] == "ivr_collect_voicemail")
    assert reg_vm["attributes"]["sayPlayAttributes"].get("audioUrl"), "regular greeting missing — stop"
    br = branches()
    nodes, bids, eid = ifelse(f"{P} Christmas week (remove after 12/27)", notice["id"], br, f"{P} Normal days")
    notice["next"] = nodes[0]["id"]
    first["parent"] = first["parentKey"] = eid
    nodes[-1]["next"] = first["id"]
    used = max(int(t.get("stepIndex") or 0) for t in tpl)
    for i, b in enumerate(bids):
        tag, vm = nid(), nid()
        nodes[1 + i]["next"] = tag
        sp = copy.deepcopy(reg_vm["attributes"]["sayPlayAttributes"])
        sp.update(widgetType="say", message=VM_TEXT)
        attrs = copy.deepcopy(reg_vm["attributes"])
        attrs["sayPlayAttributes"] = sp
        attrs["isSayPlayOn"] = True
        used += 1
        nodes += [{"id": tag, "name": f"{P} Tag missed call", "type": "add_contact_tag", "order": 0, "parent": b,
                   "parentKey": b, "next": vm, "attributes": {"tags": ["missed call"], "type": "add_contact_tag"}},
                  {"id": vm, "name": f"{P} Holiday voicemail", "order": 1, "type": "ivr_collect_voicemail",
                   "stepIndex": used, "parent": b, "parentKey": tag, "attributes": attrs}]
    return tpl + nodes


def on_sms(tpl: list) -> list:
    if any(mine(t) for t in tpl):
        raise SystemExit(f"workflow already has {P} nodes")
    first = next(t for t in tpl if not t.get("parent") and not t.get("parentKey"))
    nodes, bids, eid = ifelse(f"{P} Christmas week SMS (remove after 12/27)", "", branches(), f"{P} Normal days")
    nodes[0].pop("parentKey")
    nodes[0]["order"] = 0
    first["parent"] = first["parentKey"] = eid
    nodes[-1]["next"] = first["id"]
    for i, b in enumerate(bids):
        s = nid()
        nodes[1 + i]["next"] = s
        nodes.append({"id": s, "name": f"{P} Holiday SMS", "type": "sms", "order": 0, "parent": b, "parentKey": b,
                      "attributes": {"body": SMS_TEXT, "attachments": []}})
    return nodes + tpl


def off(tpl: list, only_test: bool = False) -> list:
    by = {t["id"]: t for t in tpl}
    main = next((t for t in tpl if (t.get("name") or "").startswith(f"{P} Christmas week")), None)
    if not main:
        return tpl
    if only_test:
        test = next((by[b] for b in main["next"] if by[b]["name"] == f"{P} ZZ TEST"), None)
        if not test:
            return tpl
        drop, n = {test["id"]}, test.get("next")
        while n:
            drop.add(n)
            n = by[n].get("next")
        main["next"] = [x for x in main["next"] if x != test["id"]]
        main["attributes"]["branches"] = [b for b in main["attributes"]["branches"] if b["id"] != test["id"]]
        for b in main["next"]:
            by[b]["sibling"] = [x for x in by[b].get("sibling", []) if x != test["id"]]
        return [t for t in tpl if t["id"] not in drop]
    else_node = next(by[b] for b in main["next"] if by[b]["attributes"].get("else"))
    original = by[else_node["next"]]
    original.pop("parent", None)
    if main.get("parentKey"):
        by[main["parentKey"]]["next"] = original["id"]
        original["parentKey"] = main["parentKey"]
    else:
        original.pop("parentKey", None)
    return [t for t in tpl if not mine(t)]


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "plan"
    a = Agency()
    BDIR.mkdir(parents=True, exist_ok=True)
    for wid, fn in ((IVR, on_ivr), (MISSED, on_sms), (AFTER, on_sms)):
        live = a.workflow(LOC, wid)
        tpl = copy.deepcopy(live["workflowData"]["templates"])
        if mode == "plan":
            new = fn(copy.deepcopy(tpl))
            print(live["name"], live["status"], len(tpl), "→", len(new), "nodes")
            continue
        (BDIR / f"workflow-{wid}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(live))
        new = fn(tpl) if mode == "on" else off(tpl, only_test=(mode == "notest"))
        save(a, wid, live, new)
        time.sleep(5)
        now = a.workflow(LOC, wid)
        names = [t.get("name") for t in now["workflowData"]["templates"]]
        print(now["name"], now["status"], len(names), f"nodes; {P}:", sum(1 for n in names if (n or "").startswith(P)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
