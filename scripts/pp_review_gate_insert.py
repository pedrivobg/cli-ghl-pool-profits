#!/usr/bin/env python3
"""Put the model's NPS gate in FRONT of an account's own Review Request steps (Pedro 7/12).

For accounts whose Review Request is their own version (BluVantage: own texts/timing; Orange Tree / Clear Conceptz:
own pipeline), so pp_mirror leaves it alone. Triggers, branches and waits stay exactly as they are. In every chain
that ends in review steps (the first `review_request` step to the end of that chain), this inserts, right before
them, the model's gate copied from a reference account (Reign, already on the model):

    SMS - Request NPS Feedback → wait up to 7 days for NPS Score
        score 4-5 → the account's OWN review steps (moved here unchanged: texts, link)
        score 1-3 → SMS - Ask What Went Wrong + Notify Team - Negative Feedback
        no score  → nothing

Needs in the account: NPS Score field + NPS form + nps_survey_link (pp_nps --apply), friendly_business_name.
Templates "NPS Survey - SMS Request" / "NPS - Feedback Request (below 5)" are created from the reference when missing.

    python3 scripts/pp_review_gate_insert.py --only "BluVantage"            # plan
    python3 scripts/pp_review_gate_insert.py --only "BluVantage" --apply    # backup + PUT
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
import time
import uuid

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from _common import load_dotenv  # noqa: E402
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency, match_location, slugify  # noqa: E402

REF_LOC = "jvu0xE8rfMFiT00he8m7"  # Reign Pool Services: model Review Request since 7/12
NPS_TPL, FEEDBACK_TPL = "NPS Survey - SMS Request", "NPS - Feedback Request (below 5)"
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def reference(a: Agency) -> dict:
    wid = next(w["id"] for w in a.workflows(REF_LOC) if w["name"] == "Review Request")
    tpl = a.workflow(REF_LOC, wid)["workflowData"]["templates"]
    by = {t["id"]: t for t in tpl}
    head = next(t for t in tpl if t["type"] == "sms" and t["name"] == "SMS - Request NPS Feedback")
    # subtree = head, the multi-path wait, and everything below the wait
    wait = by[head["next"]]
    keep = {head["id"], wait["id"]}
    changed = True
    while changed:
        changed = False
        for t in tpl:
            if t["id"] not in keep and t.get("parent") in keep:
                keep.add(t["id"])
                changed = True
    sub = [copy.deepcopy(t) for t in tpl if t["id"] in keep]
    high = next(t for t in sub if t["name"] == "High NPS Score Detected")
    drop = {t["id"] for t in sub if t.get("parent") == high["id"]}  # the reference's own review steps
    sub = [t for t in sub if t["id"] not in drop]
    for t in sub:
        if t["id"] == high["id"]:
            t.pop("next", None)
    field = next(c["conditionSubType"] for c in json.loads(json.dumps(wait))["attributes"]["condition"]["branches"][0]
                 ["segments"][0]["conditions"])
    snips = {s["_id"]: s for s in a.snippets(REF_LOC)}
    tpls = {t["attributes"]["template_id"]: snips[t["attributes"]["template_id"]] for t in sub
            if t["type"] == "sms" and (t.get("attributes") or {}).get("template_id")}
    return {"sub": sub, "head": head["id"], "high": high["id"], "parent": head["parent"], "field": field,
            "templates": tpls}


def account_ids(a: Agency, loc: str, ref: dict, apply: bool) -> dict[str, str]:
    fields = a.call("GET", SERVICES, f"/locations/{loc}/customFields")["customFields"]
    nps = next((f for f in fields if f["name"].strip().lower() == "nps score"), None)
    if not nps:
        raise SystemExit("   sem campo NPS Score: rodar pp_nps.py --apply antes")
    cvs = {c.get("fieldKey"): c.get("value") for c in a.call("GET", SERVICES, f"/locations/{loc}/customValues")["customValues"]}
    for key in ("nps_survey_link", "friendly_business_name"):
        if not (cvs.get("{{ custom_values.%s }}" % key) or "").strip():
            raise SystemExit(f"   custom value {key} vazio: preencher antes")
    ids = {ref["field"]: nps["id"]}
    have = {s["name"].strip(): s["_id"] for s in a.snippets(loc)}
    for rid, sn in ref["templates"].items():
        name = sn["name"].strip()
        if name in have:
            ids[rid] = have[name]
            continue
        print(f"   cria template '{name}'")
        if apply:
            res = a.call("POST", BACKEND, f"/snippets/{loc}", body={"name": name, "type": sn["type"], "template": sn["template"]})
            r = res.get("snippet") or res
            ids[rid] = r.get("_id") or r.get("id")
        else:
            ids[rid] = f"<novo {name}>"
    return ids


def insert(tpl: list[dict], ref: dict, ids: dict[str, str]) -> list[str]:
    """Insert the gate before each chain's review tail. Returns a description per insertion."""
    by = {t["id"]: t for t in tpl}
    done = []
    heads = [t for t in tpl if t["type"] == "review_request" and not (
        by.get(t.get("parentKey")) and by[t["parentKey"]]["type"] in ("review_request",) and by[t["parentKey"]].get("next") == t["id"])]
    for first in heads:
        if first.get("parentKey") in by and by[first["parentKey"]].get("type") == "if_else" \
                and by[first["parentKey"]]["name"] == "High NPS Score Detected":
            continue  # already gated
        # the tail: first review step to the end of its chain
        tail, cur = [], first
        while cur:
            tail.append(cur)
            nxt = cur.get("next")
            if isinstance(nxt, list):
                raise SystemExit(f"   {first['name']}: a cadeia ramifica depois do review — não mexi")
            cur = by.get(nxt) if nxt else None
        prev = by.get(first.get("parentKey"))
        branch = first.get("parent")
        sub = json.loads(json.dumps(ref["sub"]))
        raw = json.dumps(sub)
        umap = {u: str(uuid.uuid4()) for u in set(UUID.findall(raw)) if u != ref["parent"]}
        umap[ref["parent"]] = branch  # reference's branch → this chain's branch
        raw = UUID.sub(lambda m: umap.get(m.group(0), m.group(0)), raw)
        for old, new in ids.items():
            raw = raw.replace(old, new)
        sub = json.loads(raw)
        head = next(t for t in sub if t["id"] == umap[ref["head"]])
        high = next(t for t in sub if t["id"] == umap[ref["high"]])
        head["parentKey"] = prev["id"] if prev else branch
        if prev:  # previous step (or the branch node itself) now leads to the gate
            prev["next"] = head["id"]
        # the account's own review steps go under "High NPS Score Detected", unchanged
        tail[0]["parent"], tail[0]["parentKey"] = high["id"], high["id"]
        for t in tail[1:]:
            t["parent"] = high["id"]
        high["next"] = tail[0]["id"]
        pos = tpl.index(first)
        tpl[pos:pos] = sub
        by = {t["id"]: t for t in tpl}
        done.append(f"antes de '{first['name']}' (+{len(tail) - 1} passo(s)) no ramo '{(by.get(branch) or {}).get('name')}'")
    return done


# Ed 8/12: BluVantage e Orange Tree mantem o processo de review proprio, sem gate. Nunca aplicar nelas.
KEEP_OWN = ("bluvantage", "orange tree")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", required=True)
    ap.add_argument("--workflow", default="Review Request")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    loc = match_location(a.locations(), args.only)
    print(f"== {loc['name']}")
    if any(k in loc["name"].lower() for k in KEEP_OWN):
        print("RECUSADO: Ed 8/12 = manter o Review Request proprio desta conta como esta (nao mudar).")
        return 1
    ref = reference(a)
    ids = account_ids(a, loc["id"], ref, args.apply)
    for w in [w for w in a.workflows(loc["id"]) if w["name"] == args.workflow]:
        wf = a.workflow(loc["id"], w["id"])
        tpl = wf["workflowData"]["templates"]
        new = json.loads(json.dumps(tpl))
        did = insert(new, ref, ids)
        print(f"   {w['name']} [{wf['status']}] {w['id'][:8]}: " + ("; ".join(did) if did else "nada a fazer"))
        if not did or not args.apply:
            continue
        bdir = os.path.join(ROOT, "backup", slugify(loc["name"]))
        os.makedirs(bdir, exist_ok=True)
        with open(os.path.join(bdir, f"review-request-gate-insert-{w['id'][:8]}-{time.strftime('%Y%m%d-%H%M%S')}.json"), "w") as f:
            json.dump(wf, f)
        a.call("PUT", BACKEND, f"/workflow/{loc['id']}/{w['id']}", body={
            "name": wf["name"], "version": wf.get("version", 1), "status": wf["status"], "parentId": wf.get("parentId"),
            "allowMultiple": wf.get("allowMultiple", True), "workflowData": {"templates": new}})
        after = a.workflow(loc["id"], w["id"])
        n = sum(1 for t in after["workflowData"]["templates"] if t["name"] == "High NPS Score Detected")
        print(f"   ✓ gravado: status {after['status']}, {n} gate(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
