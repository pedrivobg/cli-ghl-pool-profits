#!/usr/bin/env python3
"""The Pool Keepers (BurchTech, live client account): Skimmer approval -> CRM card to Won (Pedro approved 30/11).

Nathan 30/11: Skimmer stays in charge of the conversion (website lead in Skimmer -> quote -> approval turns it into a
customer). The CRM follows: the hourly Skimmer note on the contact ("CustomerAdded ..." or "... changed to Active")
moves the contact's open card in Pool Leads to "Won - Weekly Pool Service" (the note doesn't say weekly vs one-time; the
team switches the stage by hand). Only contacts that came in as a lead (tag "new lead", set by our call/SMS/form flows)
get the update, so a long-time customer's note never creates a card. CRM -> Skimmer customer creation stays off.

New flow "Skimmer Note - Lead Won" (DRAFT; publish only with Pedro's OK): Note Added -> copy {{note.body}} to
"Skimmer Last Note" -> if (note has a conversion marker) AND (has tag "new lead") -> Create/Update Opportunity in Pool
Leads at Won - Weekly Pool Service (updates the existing card). Nothing is sent to anyone.

    GHL_AGENCY=burchtech python3 scripts/pk_note_won.py           # plan
    GHL_AGENCY=burchtech python3 scripts/pk_note_won.py --apply   # create the flow as draft
    GHL_AGENCY=burchtech python3 scripts/pk_note_won.py --test    # ZZ TEST copy + contacts, all deleted after
    GHL_AGENCY=burchtech python3 scripts/pk_note_won.py --publish # only with Pedro's OK
"""
from __future__ import annotations

import argparse
import sys
import time

from _common import load_dotenv
from pk_lead_flows import BDIR, LOC, PIPE, STAGE, backup, field_id, new_flow, wait_for
from ps_ads_forms import chain, cond, if_else

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

NAME = "Skimmer Note - Lead Won"
WON = "9ffb8810-e505-4e91-bc89-f42b15d4a092"  # 🏆 Won - Weekly Pool Service
MARKERS = ["CustomerAdded", "changed to Active"]
LEAD_TAG = "new lead"


def won() -> tuple[str, str, dict]:
    return ("create_opportunity", "Move card to Won - Weekly", {
        "fields": [], "type": "create_opportunity", "pipeline_id": PIPE, "pipeline_stage_id": WON,
        "opportunity_name": "{{contact.name}}", "opportunity_status": "open"})


def gate(fid: str, parent_key: str | None, order: int) -> tuple[list[dict], str]:
    nodes, head = if_else("Skimmer conversion of a CRM lead?",
                          [("Converted lead", [cond(fid, "contains", m) for m in MARKERS], [won()])],
                          "Other note", [], parent_key=parent_key, order=order)
    # 2nd segment (AND): the contact came in as a lead
    nodes[0]["attributes"]["branches"][0]["segments"].append(
        {"__segmentId": f"seg-{head[:8]}", "operator": "or", "conditions": [cond("tags", "index-of-true", [LEAD_TAG])]})
    return nodes, head


def steps(fid: str) -> list[dict]:
    copy_ = ("update_contact_field", "Copy note text", {
        "type": "update_contact_field", "actionType": "update_field_data",
        "fields": [{"field": fid, "value": "{{note.body}}", "title": "Skimmer Last Note", "type": "text", "date": ""}]})
    first = chain([copy_])
    nodes, head = gate(fid, first[0]["id"], 1)
    first[0]["next"] = head
    return [*first, *nodes]


def apply(a: Agency) -> str:
    flows = {w["name"]: w["id"] for w in a.workflows(LOC)}
    if NAME in flows:
        print("já existe:", flows[NAME])
        return flows[NAME]
    st = steps(field_id(a, False))
    res = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": NAME, "status": "draft"})
    wid = res.get("id") or res.get("_id")
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": NAME, "version": 1, "status": "draft",
           "allowMultiple": True, "workflowData": {"templates": st}})
    trig = {"type": "note_add", "name": "Note Added", "masterType": "highlevel", "schedule_config": {}, "conditions": [],
            "workflowId": wid, "workflow_id": wid, "location_id": LOC, "targetActionId": st[0]["id"],
            "actions": [{"workflow_id": wid, "type": "add_to_workflow"}]}
    t = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=trig)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={**trig, "id": t["id"]})
    time.sleep(5)
    w = a.workflow(LOC, wid)
    print(NAME, wid, w["status"], [s["name"] for s in w["workflowData"]["templates"]],
          [(t["type"], t.get("active")) for t in a.triggers(LOC, wid)])
    return wid


def test(a: Agency) -> int:
    fid = field_id(a, False)
    made, zz, bad = [], None, 0

    def contact(last: str, phone: str, tag_list: list[str]) -> str:
        c = a.call("POST", SERVICES, "/contacts/", body={"locationId": LOC, "firstName": "ZZ TEST", "lastName": last,
                   "phone": phone, "tags": tag_list,
                   "customFields": [{"id": fid, "field_value": "CustomerAdded ZZ TEST. Logged by: System"}]})
        made.append((c.get("contact") or c)["id"])
        return made[-1]

    def opps(cid: str):
        return a.get(SERVICES, "/opportunities/search", {"location_id": LOC, "contact_id": cid}).get("opportunities")

    try:
        # ZZ copy: same gate, tag trigger nobody uses, contacts enrolled by API (field already holds the note text)
        nodes, _ = gate(fid, None, 0)
        zz = new_flow(a, "ZZ TEST pk note won", {"type": "contact_tag", "name": "Contact Tag", "masterType": "highlevel",
                      "schedule_config": {}, "conditions": [{"operator": "index-of-true", "field": "tagsAdded",
                      "value": "zz never", "title": "Tag Added", "type": "select", "id": "tag-added"}]}, nodes, True)
        time.sleep(5)
        lead = contact("Won Lead", "+15055550171", [LEAD_TAG])
        card = a.call("POST", SERVICES, "/opportunities/", body={"locationId": LOC, "pipelineId": PIPE,
                      "pipelineStageId": STAGE, "contactId": lead, "name": "ZZ TEST Won Lead", "status": "open"})
        card_id = (card.get("opportunity") or card)["id"]
        a.call("POST", SERVICES, f"/contacts/{lead}/workflow/{zz}", body={})
        got = wait_for(lambda: [o for o in opps(lead) or [] if o["pipelineStageId"] == WON])
        all_ = opps(lead) or []
        ok = bool(got) and len(all_) == 1 and all_[0]["id"] == card_id
        bad += not ok
        print("lead com card:", "ok (mesmo card → Won, sem card novo)" if ok else "FALHOU",
              [(o["id"] == card_id, o["pipelineStageId"]) for o in all_])
        old = contact("Old Customer", "+15055550172", [])
        a.call("POST", SERVICES, f"/contacts/{old}/workflow/{zz}", body={})
        time.sleep(30)
        o2 = opps(old)
        bad += bool(o2)
        print("cliente antigo (sem tag new lead):", "ok, sem card" if not o2 else f"FALHOU {o2}")
    finally:
        for cid in made:
            for o in opps(cid) or []:
                a.call("DELETE", SERVICES, f"/opportunities/{o['id']}")
            a.call("DELETE", SERVICES, f"/contacts/{cid}")
        if zz:
            a.call("DELETE", BACKEND, f"/workflow/{LOC}/{zz}")
        print("teste apagado:", len(made), "contatos, fluxo ZZ", bool(zz))
    return 1 if bad else 0


def publish(a: Agency) -> None:
    wid = next(w["id"] for w in a.workflows(LOC) if w["name"] == NAME)
    w = a.workflow(LOC, wid)
    backup(f"workflow-{wid}", {"workflow": w, "triggers": a.triggers(LOC, wid)})
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={"name": NAME, "version": w.get("version", 1),
           "status": "published", "allowMultiple": True, "workflowData": w["workflowData"]})
    print(NAME, a.workflow(LOC, wid)["status"], BDIR)


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--apply", action="store_true")
    g.add_argument("--test", action="store_true")
    g.add_argument("--publish", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    if a.location(LOC)["name"] != "The Pool Keepers":
        sys.exit("token errado (GHL_AGENCY=burchtech)")
    if args.apply:
        apply(a)
    elif args.test:
        return test(a)
    elif args.publish:
        publish(a)
    else:
        print(NAME, "→", [s["name"] for s in steps("FIELD")], "markers", MARKERS, "+ tag", LEAD_TAG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
