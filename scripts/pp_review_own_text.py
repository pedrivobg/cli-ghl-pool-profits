#!/usr/bin/env python3
"""Review Request with the client's own text (Sparkling/Ed 7/12).

The model's "Email/SMS - Send Review Request" steps are native `review_request` steps: their wording lives in
Settings → Reputation, which has no known API. For a client that wants its own words, this turns those two steps
into a normal e-mail step and SMS step, each with its own template, pointing at {{custom_values.google_review_link}}
(the account's own Google place). The text itself then comes from config/<client>_wording.json via pp_wording.py
(and an account with a wording config is skipped by pp_mirror --apply, so the model won't overwrite it).

    python3 scripts/pp_review_own_text.py --only "Sparkling Clear"            # plan
    python3 scripts/pp_review_own_text.py --only "Sparkling Clear" --apply    # backup + PUT

Same step ids and positions (the Go To / branch structure is untouched); backup in backup/<slug>/.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from _common import load_dotenv  # noqa: E402
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency, match_location, slugify  # noqa: E402

LINK_KEY = "google_review_link"
SMS_NAME = "Review Request - SMS (own text)"
EMAIL_NAME = "Review Request - Email (own text)"
PLACEHOLDER_SMS = "Thank you! Would you share your experience on Google? {{custom_values.google_review_link}}"
PLACEHOLDER_HTML = '<p>Thank you! <a href="{{custom_values.google_review_link}}">Leave us a Google review</a></p>'


def ensure_link(a: Agency, loc: dict, apply: bool) -> None:
    cvs = a.call("GET", SERVICES, f"/locations/{loc['id']}/customValues")["customValues"]
    have = next((c for c in cvs if LINK_KEY in (c.get("fieldKey") or "")), None)
    if have and (have.get("value") or "").strip():
        print(f"   google_review_link = {have['value']}")
        return
    place = loc.get("googlePlacesId")
    if not place:
        raise SystemExit("   sem googlePlacesId nem google_review_link: preencher o link antes")
    link = f"https://search.google.com/local/writereview?placeid={place}"
    print(f"   google_review_link ← {link}")
    if apply:
        if have:
            a.call("PUT", SERVICES, f"/locations/{loc['id']}/customValues/{have['id']}", body={"name": have["name"], "value": link})
        else:
            a.call("POST", SERVICES, f"/locations/{loc['id']}/customValues", body={"name": "Google Review Link", "value": link})


def snippet(a: Agency, loc: str, name: str, typ: str, template: dict, apply: bool) -> str:
    hit = next((s for s in a.snippets(loc) if s["name"].strip() == name), None)
    if hit:
        return hit["_id"]
    print(f"   cria template '{name}'")
    if not apply:
        return f"<novo {name}>"
    res = a.call("POST", BACKEND, f"/snippets/{loc}", body={"name": name, "type": typ, "template": template})
    r = res.get("snippet") or res
    return r.get("_id") or r.get("id")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", required=True)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    locs = a.locations()
    loc = match_location(locs, args.only)
    full = a.call("GET", SERVICES, f"/locations/{loc['id']}")["location"]
    print(f"== {full['name']}")
    ensure_link(a, full, args.apply)
    wid = next(w["id"] for w in a.workflows(loc["id"]) if w["name"] == "Review Request")
    wf = a.workflow(loc["id"], wid)
    steps = wf["workflowData"]["templates"]
    native = [s for s in steps if s["type"] == "review_request"]
    if not native:
        print("   já sem passos review_request nativos — nada a fazer")
        return 0
    sms_id = snippet(a, loc["id"], SMS_NAME, "sms", {"attachments": [], "body": PLACEHOLDER_SMS}, args.apply)
    email_id = snippet(a, loc["id"], EMAIL_NAME, "email",
                       {"attachments": [], "html": PLACEHOLDER_HTML, "subject": "Thank you!"}, args.apply)
    for s in native:
        kind = (s.get("attributes") or {}).get("review_type")
        print(f"   {s['name']}: review_request ({kind}) → {kind}")
        if kind == "sms":
            s["type"] = "sms"
            s["attributes"] = {"template_id": sms_id, "attachments": []}
        else:
            s["type"] = "email"
            s["attributes"] = {"template_id": email_id, "templatesource": "snippet", "templateCreationMode": "existing",
                               "subject": "Thank you!", "html": PLACEHOLDER_HTML, "preHeader": "", "from_email": "",
                               "from_name": "", "attachments": [], "conditions": [], "fieldDefaults": {},
                               "htmlDefaults": {}, "isCloned": False}
    if not args.apply:
        return 0
    bdir = os.path.join(ROOT, "backup", slugify(full["name"]))
    os.makedirs(bdir, exist_ok=True)
    with open(os.path.join(bdir, f"review-request-own-text-{time.strftime('%Y%m%d-%H%M%S')}.json"), "w") as f:
        json.dump(a.workflow(loc["id"], wid), f)
    a.call("PUT", BACKEND, f"/workflow/{loc['id']}/{wid}",
           body={"name": wf["name"], "version": wf.get("version", 1), "status": wf["status"],
                 "parentId": wf.get("parentId"), "workflowData": {"templates": steps}})
    after = a.workflow(loc["id"], wid)
    left = [s["name"] for s in after["workflowData"]["templates"] if s["type"] == "review_request"]
    if left or after.get("status") != wf["status"]:
        raise SystemExit(f"   ✗ depois do PUT: status={after.get('status')} review_request={left}")
    print("   ✓ gravado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
