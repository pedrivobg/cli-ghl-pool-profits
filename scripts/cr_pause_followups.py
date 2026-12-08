#!/usr/bin/env python3
"""Corolla: tag "pause follow-up" stops the automatic lead texts for that contact (Josh, 8/12).

    python3 scripts/cr_pause_followups.py            # plan
    python3 scripts/cr_pause_followups.py --apply    # create + publish "Pause Follow-ups (tag)"
    python3 scripts/cr_pause_followups.py --test     # ZZ TEST contact (no phone/email): tag -> removed

Workflow: tag added "pause follow-up" -> remove from the follow-up sequences -> remove the tags
"pause follow-up" and "follow-up" (so the tag can be used again). Moving the card to a stage later
starts that stage's automations normally.
"""
from __future__ import annotations

import argparse, json, sys, time, uuid

from _common import ROOT, load_dotenv
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency

LOC = "hhXkAONzl78btBsxb35f"
NAME = "Pause Follow-ups (tag)"
TAG = "pause follow-up"
STOP = {  # workflows that text a lead on a timer
    "Missed New Lead - Initial SMS Follow-up": "2214ca96-0fec-490a-852d-cce00aa392a1",
    "No Response Follow-up": "a8ae2100-0ebb-45b4-9f91-a2f0d3b4c568",
    "Quote Sent Follow-up": "51c99420-0276-4c51-bdf4-48485ea28875",
    "No-Show Follow-up": "70514c9b-e823-408c-97c3-89a75fef6aa4",
}
NOSHOW = STOP["No-Show Follow-up"]


def steps(a: Agency) -> list[dict]:
    src = next(s for s in a.workflow(LOC, NOSHOW)["workflowData"]["templates"] if s["type"] == "remove_from_workflow")
    i1, i2 = str(uuid.uuid4()), str(uuid.uuid4())
    s1 = json.loads(json.dumps(src))
    s1.update({"id": i1, "name": "Stop lead follow-ups", "order": 0, "next": i2})
    s1.pop("parentKey", None); s1.pop("parent", None)
    s1["attributes"]["workflow_id"] = list(STOP.values())
    s2 = {"id": i2, "name": "Remove pause tag", "type": "remove_contact_tag", "order": 1, "parentKey": i1,
          "attributes": {"type": "remove_contact_tag", "tags": [TAG, "follow-up"]}}
    return [s1, s2]


def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--apply", action="store_true"); p.add_argument("--test", action="store_true")
    args = p.parse_args(); load_dotenv(); a = Agency()
    flows = {w["name"]: (w.get("id") or w.get("_id")) for w in a.workflows(LOC)}
    for n, w in STOP.items():
        assert flows.get(n) == w, f"{n} mudou: {flows.get(n)}"
    if args.test:
        c = a.call("POST", SERVICES, "/contacts/", body={"locationId": LOC, "firstName": "ZZ TEST", "lastName": "Pause"})
        cid = (c.get("contact") or c)["id"]
        try:
            a.call("POST", SERVICES, f"/contacts/{cid}/tags", body={"tags": ["follow-up", TAG]})
            ok = False
            for _ in range(12):
                time.sleep(10)
                tags = (a.get(SERVICES, f"/contacts/{cid}").get("contact") or {}).get("tags", [])
                print("   tags:", tags)
                if TAG not in tags and "follow-up" not in tags:
                    ok = True; break
            print("TESTE", "OK" if ok else "FALHOU")
        finally:
            a.call("DELETE", SERVICES, f"/contacts/{cid}")
            print("   contato de teste apagado")
        return 0
    if NAME in flows:
        print("já existe:", flows[NAME]); return 0
    print(f"cria '{NAME}': tag '{TAG}' -> sai de {list(STOP)} -> tira as tags")
    if not args.apply:
        return 0
    a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": TAG})
    parent = a.workflow(LOC, NOSHOW).get("parentId")
    res = a.call("POST", BACKEND, f"/workflow/{LOC}", body={"name": NAME, "parentId": parent, "status": "draft"})
    wid = res.get("id") or res.get("_id")
    tpl = steps(a)
    body = {"name": NAME, "version": 1, "status": "draft", "parentId": parent, "allowMultiple": True,
            "workflowData": {"templates": tpl}}
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body=body)
    trig = {"type": "contact_tag", "name": "Contact Tag", "masterType": "highlevel", "schedule_config": {},
            "conditions": [{"operator": "index-of-true", "field": "tagsAdded", "value": TAG, "title": "Tag Added",
                            "type": "select", "id": "tag-added"}],
            "workflowId": wid, "workflow_id": wid, "location_id": LOC, "targetActionId": tpl[0]["id"],
            "actions": [{"workflow_id": wid, "type": "add_to_workflow"}]}
    t = a.call("POST", BACKEND, f"/workflow/{LOC}/trigger", body=trig)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={**trig, "id": t["id"]})
    live = a.workflow(LOC, wid)
    a.call("PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={**body, "status": "published", "version": live.get("version", 1),
                                                         "workflowData": {"templates": live["workflowData"]["templates"]}})
    time.sleep(4)
    got = a.workflow(LOC, wid); trs = [x for x in a.triggers(LOC, wid) if not x.get("deleted")]
    print(wid, got["status"], [(x["type"], x.get("active")) for x in trs], [s["type"] for s in got["workflowData"]["templates"]])
    return 0


if __name__ == "__main__":
    sys.exit(main())
