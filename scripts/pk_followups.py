#!/usr/bin/env python3
"""The Pool Keepers (BurchTech, LIVE client account): follow-ups Nathan approved on 1/12, built IN DRAFT.

Source: Gmail thread "Skimmer + your CRM: review and next steps" (Nathan's PDF "TPK_Automations_for_Pedro-2.pdf" with the
M-texts, my answers of 1/12 and his "It all sounds good to me" + alert recipients). Nothing here is published and no flow
here can fire while it is draft (draft = trigger inactive). Publication only after the walkthrough (6/1) and Pedro's OK.

Skimmer writes an hourly note on the contact; the first word is the event (real notes read 17/12):
  QuoteSent - Quote 378 sent by email and text            QuoteApproved - Quote 356 approved
  JobCreatedFromQuote - Job 154 converted from Quote 358  JobCompleted - Job 155 completed
  RouteAssignmentAdded - ... Tuesday - weekly - <date> with no end   (one-off route = "<date> through <date>")
  WorkOrderScheduled / WorkOrderFinished                  CustomerStatusChanged - Customer status changed to Active
  ("... to Inactive" not seen yet; CustomerRouteReactivated = routes back to Active after an overdue invoice)

Flows (all DRAFT):
  Skimmer Note - Follow-up Router   Note Added → copy note → one branch per event (tags, card moves, start/stop flows)
  Lead Follow-up Stop               reply / answered call (in or out) / card Won or Lost → stop M3-M5 (and M6-M7)
  Lead Follow-up (M3-M5)            tag "new lead" → day 1 M3, day 3 M4, day 7 M5 (skips engaged leads, quotes, customers)
  Quote Follow-up (M6-M7)           from Router on QuoteSent → day 2 M6, day 5 M7; stops on approval/reply/Won/Lost
  Quote Follow-up 90 days (M17)     from Router on QuoteSent → day 90 email, only if never approved / not customer / no DND
  Weekly Customer Check-in + Review (M12-M13)  from Router on a new weekly route of a CRM lead → day 90 M12, day 97 M13
  One-Time Job Review (M13)         from Router when a CRM lead's one-time job is finished → day 3 M13
  Low Review Alert (3 stars or less)  review ≤ 3 → email nathan@ + hello@, text Nathan (user)
  Win-back (wording pending)        from Router on "changed to Inactive" → day 45 text (M18-M23 are ON HOLD: text = proposal)

    GHL_AGENCY=burchtech python3 scripts/pk_followups.py            # plan (reads only)
    GHL_AGENCY=burchtech python3 scripts/pk_followups.py --apply    # create missing flows as DRAFT + tags
    GHL_AGENCY=burchtech python3 scripts/pk_followups.py --apply --update   # also rebuild steps of our existing DRAFTS
    GHL_AGENCY=burchtech python3 scripts/pk_followups.py --verify   # read back structure of our flows
    GHL_AGENCY=burchtech python3 scripts/pk_followups.py --alerts   # which published lead-alert steps need the recipients
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import uuid

from _common import ROOT, load_dotenv
from pp_won_stage import IS_OPS, NEST

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency, GHLError

LOC = "KjLd769fprQ2EaBI9Cro"
NATHAN = "8eLpUBJkMq5GTZy264Cu"  # user phone +1 805-748-7008 (receives the current "Text Nathan" alerts)
EMAILS = ["nathan@thepoolkeepers.company", "hello@thepoolkeepers.company"]
NOTE_FIELD = "nnZ8NTuvUhxkEBA15nOR"  # "Skimmer Last Note" (same field the published note flows use)
PIPE = "WwhrLIXFLCFruCbgHZEW"
ST = {"new": "7e5d809f-3009-4632-a4cf-66415f760038", "weekly": "9ffb8810-e505-4e91-bc89-f42b15d4a092",
      "onetime": "751ab79d-f4e5-4fb3-943d-2a35361abf29", "build": "51c1401a-659a-4460-ac90-1739b884b833",
      "lost": "de780bb8-befb-460f-a0e5-587c8e65718b"}
BDIR = ROOT / "backup" / "the-pool-keepers"
BIZ = {"condition": "when", "days": [1, 2, 3, 4, 5], "start": "09:00", "end": "17:00"}  # account tz America/Los_Angeles

# tags
NEW_LEAD, CUSTOMER, ENGAGED = "new lead", "existing customer", "lead engaged"
Q_SENT, Q_APPROVED, Q_ACTIVE = "quote sent", "quote approved", "quote followup active"
WEEKLY, ONETIME, INACTIVE = "weekly route", "one time job", "inactive customer"
NEVER = ["dnd", "spam", "spam likely"]
TAGS = [ENGAGED, Q_SENT, Q_APPROVED, Q_ACTIVE, WEEKLY, ONETIME, INACTIVE, NEW_LEAD, CUSTOMER, "do not remarket", *NEVER]

N = {"router": "Skimmer Note - Follow-up Router", "stop": "Lead Follow-up Stop", "lead": "Lead Follow-up (M3-M5)",
     "quote": "Quote Follow-up (M6-M7)", "m17": "Quote Follow-up 90 days (M17)",
     "weekly": "Weekly Customer Check-in + Review (M12-M13)", "onetime": "One-Time Job Review (M13)",
     "review": "Low Review Alert (3 stars or less)", "winback": "Win-back (wording pending)"}

# ── texts (Nathan's PDF, [First name] → {{contact.first_name}}) ─────────────────────────────────────────────────────
M3 = ("Hi {{contact.first_name}}, this is Nathan with The Pool Keepers. Thanks again for reaching out! Are you still "
      "looking for help with your pool? If you'd like to talk through what you need or have questions about how we can "
      "help, just reply here. I'd be happy to chat.")
M4 = ("Hi {{contact.first_name}}, if you'd still like an estimate, I'd be happy to talk through what you're looking for and "
      "what we'd need to put one together. If you have a few photos of the pool handy, feel free to send them over. That "
      "can help us get started. Thanks again for reaching out!")
M5 = ("Hi {{contact.first_name}}, thank you again for considering The Pool Keepers. I'll leave it here for now, but if "
      "you'd like to talk about your pool down the road, please feel free to reach out. We'd be happy to hear from you "
      "whenever the timing works for you.")
M6 = ("Hi {{contact.first_name}}, this is Nathan with The Pool Keepers. I wanted to check in about the quote we sent over. "
      "If you have any questions or would like to talk through what to expect from our service, please let me know. I'm "
      "happy to walk through it with you. Thanks again for the opportunity to help with your pool!")
M7 = ("Hi {{contact.first_name}}, I wanted to check back on the quote we sent over. If you'd like to move forward or "
      "there's anything you'd like to talk through first, feel free to text me here or give us a call at 805-457-8212. "
      "I'm also happy to resend the quote if that would help. Thank you again for considering The Pool Keepers!")
M12 = ("Hi {{contact.first_name}}, I wanted to check in and see how weekly service has been going for you. Earning your "
       "trust matters to us, and I'd really appreciate hearing what's been going well or if there's anything you'd like "
       "us to give more attention to. Feel free to text me back whenever you have a chance. Thank you for giving us the "
       "opportunity to care for your pool!")
M13 = ("Hi {{contact.first_name}}, thank you for giving us the opportunity to care for your pool. We hope the care we've "
       "provided has earned your trust. If you're willing to share your experience in a Google review, we'd really "
       "appreciate it. Your review helps support our local business and means a lot to the team that cares for your "
       "pool. {{custom_values.google_review_link}}")
M17_SUBJECT = "Checking in on your pool, {{contact.first_name}}"
M17 = ["Hi {{contact.first_name}},",
       "I hope you've been doing well! A few months ago, we put together a quote for your pool. I appreciated the chance "
       "to talk with you about it and wanted to see how things have been going.",
       "If weekly service is something you're still considering, we'd be glad to talk through what your pool needs "
       "today. After each weekly visit, we send a service report with before-and-after photos, water chemistry readings, "
       "and notes from your technician so you can see what we did and what we're keeping an eye on. We also use the "
       "Langelier Saturation Index (LSI) to guide how we balance your water and help protect your pool's finish and "
       "equipment over time.",
       "If you'd like to revisit the quote or talk through any questions, feel free to reply to this email or give us a "
       "call at 805-457-8212. Thank you again for considering The Pool Keepers, {{contact.first_name}}. We appreciate the "
       "opportunity to earn your trust, and I'd be glad to hear from you whenever the timing works for you.",
       "Gratefully,<br>Nathan Smith<br>The Pool Keepers"]
# NOT approved: Nathan put M18-M23 (former-customer outreach) on hold. Proposal only, to be replaced by his wording.
WINBACK = ("Hi {{contact.first_name}}, this is Nathan with The Pool Keepers. It's been a little while and I wanted to check "
           "in on your pool. If you'd ever like us to take care of it again, just reply here and I'd be happy to help.")


# ── node builders ────────────────────────────────────────────────────────────────────────────────────────────────────
def nid() -> str:
    return str(uuid.uuid4())


def has(tag: str) -> dict:
    return _cond("tags", "index-of-true", [tag])


def lacks(tag: str) -> dict:
    return _cond("tags", "index-of-false", [tag])


def note(text: str) -> dict:
    return _cond(NOTE_FIELD, "contains", text)


def _cond(sub: str, op: str, value) -> dict:
    return {"conditionType": "contact_detail", "conditionSubType": sub, "conditionOperator": op, "conditionValue": value,
            "__conditionId": nid(), "ifElseNodeId": "", "__customFieldType__": "standard", "isWait": False,
            "nestedDropdownTypes": NEST, "allowIsOperatorTypes": IS_OPS}


def IF(name: str, branches: list[tuple[str, str, list[dict], list]], else_name: str = "Skip", else_items=None):
    """Spec of an if/else: branches = (name, "and"|"or", conditions, items). Items may end in another IF spec."""
    return ("ifelse", name, branches, else_name, else_items or [])


def build(items: list, parent: str | None = None, parent_key: str | None = None, order: int = 0) -> list[dict]:
    """Linear steps (kind, name, attrs) optionally ending in one IF spec; returns nodes with next/parent/parentKey."""
    plain = [x for x in items if x[0] != "ifelse"]
    nested = [x for x in items if x[0] == "ifelse"]
    out: list[dict] = []
    prev = parent_key
    for i, (kind, name, attrs) in enumerate(plain):
        s = {"id": nid(), "order": order + i, "name": name, "type": kind, "attributes": attrs}
        if parent:
            s["parent"] = parent
        if prev:
            s["parentKey"] = prev
        if out:
            out[-1]["next"] = s["id"]
        out.append(s)
        prev = s["id"]
    if nested:
        _, name, branches, else_name, else_items = nested[0]
        head, bids = nid(), [nid() for _ in branches] + [nid()]
        node = {"id": head, "order": order + len(plain), "name": name, "type": "if_else", "cat": "conditions",
                "nodeType": "condition-node", "next": bids, "attributes": {
                    "currentRecipeType": "CUSTOM", "operator": "and", "if": True, "conditionName": name, "version": 2,
                    "noneBranchName": else_name,
                    "branches": [{"id": bids[i], "name": bn, "operator": "and", "showErrors": False,
                                  "branchNameError": "Branch name cannot be empty!",
                                  "segments": [{"__segmentId": nid(), "operator": op, "conditions": conds}]}
                                 for i, (bn, op, conds, _) in enumerate(branches)]}}
        if parent:
            node["parent"] = parent
        if prev:
            node["parentKey"] = prev
        if out:
            out[-1]["next"] = head
        out.append(node)
        lvl = order + len(plain) + 1
        for i, (bn, sub) in enumerate([*[(b[0], b[3]) for b in branches], (else_name, else_items)]):
            last = i == len(branches)
            b = {"id": bids[i], "parent": head, "parentKey": head, "order": lvl, "name": bn, "type": "if_else",
                 "cat": "conditions", "sibling": [x for x in bids if x != bids[i]],
                 "nodeType": "branch-no" if last else "branch-yes",
                 "attributes": {"else": True} if last else
                 {"if": False, "conditionName": "Condition", "operator": "and", "branches": []}}
            out.append(b)
            if sub:
                body = build(sub, parent=bids[i], parent_key=bids[i], order=0)
                b["next"] = body[0]["id"]
                out += body
    return out


def wait(days: int, label: str | None = None) -> tuple[str, str, dict]:
    name = label or f"Wait {days} day{'s' if days > 1 else ''} (weekdays 9-5)"
    return ("wait", name, {"type": "time", "startAfter": {"type": "days", "value": days, "when": "after"}, "name": name,
                           "cat": "", "window": dict(BIZ), "windowCondition": {"field": "", "operator": "", "value": ""},
                           "isHybridAction": True, "hybridActionType": "wait", "convertToMultipath": False,
                           "transitions": []})


def sms(name: str, body: str) -> tuple[str, str, dict]:
    return ("sms", name, {"body": body, "attachments": []})


def email(name: str, subject: str, paras: list[str]) -> tuple[str, str, dict]:
    html = "".join(f'<p style="margin:0px 0px 12px 0px;">{p}</p>' for p in paras)
    return ("email", name, {"subject": subject, "html": html, "from_name": "Nathan Smith",
                            "from_email": "hello@thepoolkeepers.company", "attachments": []})


def add_tags(tags: list[str]) -> tuple[str, str, dict]:
    return ("add_contact_tag", "Add Tag " + ", ".join(tags), {"type": "add_contact_tag", "tags": tags})


def rm_tags(tags: list[str]) -> tuple[str, str, dict]:
    return ("remove_contact_tag", "Remove Tag " + ", ".join(tags), {"type": "remove_contact_tag", "tags": tags})


def card(stage: str, label: str, status: str = "open") -> tuple[str, str, dict]:
    return ("create_opportunity", f"Move card to {label}", {
        "fields": [], "type": "create_opportunity", "pipeline_id": PIPE, "pipeline_stage_id": ST[stage],
        "opportunity_name": "{{contact.name}}", "opportunity_status": status})


def add_to(wid: str, label: str) -> tuple[str, str, dict]:
    return ("add_to_workflow", f"Start {label}", {"input_trigger_params": False, "type": "add_to_workflow",
                                                  "workflow_id": wid})


def stop(wids: list[str], label: str) -> tuple[str, str, dict]:
    return ("remove_from_workflow", f"Stop {label}", {"type": "remove_from_workflow", "workflow_id": wids})


def alert_email(to: str, subject: str, lines: list[str]) -> tuple[str, str, dict]:
    html = "".join(f'<p style="margin:0px;">{x}</p>' for x in lines)
    return ("internal_notification", f"Email {to.split('@')[0]}@", {"type": "email", "email": {
        "userType": "custom_email", "to": to, "subject": subject, "html": html}})


def alert_sms_user(body: str) -> tuple[str, str, dict]:
    return ("internal_notification", "Text Nathan", {"type": "sms", "sms": {
        "body": body, "userType": "user", "selectedUser": [NATHAN], "attachments": []}})


def guard(name: str, skip: list[str], items: list, need: list[str] | None = None):
    """Continue only if the contact has every tag in `need` and none in `skip`."""
    return IF(name, [("Go on", "and", [has(t) for t in need or []] + [lacks(t) for t in skip], items)], "Stop here")


# ── flows ────────────────────────────────────────────────────────────────────────────────────────────────────────────
LEAD_SKIP = [ENGAGED, Q_SENT, CUSTOMER, WEEKLY, ONETIME, *NEVER]


def lead_steps(ids: dict) -> list:
    m5 = [sms("M5 - Close the follow-up", M5)]
    m4 = [sms("M4 - Help with an estimate", M4), wait(4), guard("Still no reply? (before M5)", LEAD_SKIP, m5)]
    m3 = [sms("M3 - Reopen the conversation", M3), wait(2), guard("Still no reply? (before M4)", LEAD_SKIP, m4)]
    return [wait(1), guard("Still no reply / call / quote? (before M3)", LEAD_SKIP, m3)]


def quote_steps(ids: dict) -> list:
    skip = [CUSTOMER, *NEVER]
    m7 = [sms("M7 - Move forward or resend", M7), rm_tags([Q_ACTIVE])]
    m6 = [sms("M6 - Questions about the quote", M6), wait(3),
          guard("Quote still open? (before M7)", skip, m7, need=[Q_ACTIVE])]
    return [add_tags([Q_ACTIVE]), wait(2), guard("Quote still open? (before M6)", skip, m6, need=[Q_ACTIVE])]


def m17_steps(ids: dict) -> list:
    skip = [Q_APPROVED, CUSTOMER, WEEKLY, ONETIME, "do not remarket", *NEVER]
    return [wait(90, "Wait 90 days after QuoteSent (weekdays 9-5)"),
            guard("Never approved / not a customer / no opt-out?", skip,
                  [email("M17 - Later quote follow-up (email)", M17_SUBJECT, M17)])]


def weekly_steps(ids: dict) -> list:
    skip = [INACTIVE, *NEVER]
    m13 = [sms("M13 - Google review invite", M13)]
    m12 = [sms("M12 - Private service check-in", M12), wait(7),
           guard("Still an active customer? (before M13)", skip, m13)]
    return [wait(90, "Wait 90 days after the weekly route starts (weekdays 9-5)"),
            guard("Still an active customer? (before M12)", skip, m12)]


def onetime_steps(ids: dict) -> list:
    return [wait(3, "Wait 3 days after the job is finished (weekdays 9-5)"),
            guard("Not a weekly customer / no opt-out?", [WEEKLY, *NEVER], [sms("M13 - Google review invite", M13)])]


def review_steps(ids: dict) -> list:
    subj = "⚠️ New Google review of 3 stars or less - The Pool Keepers"
    lines = ["A new Google review of 3 stars or less just came in.", "",
             "Reviewer: {{contact.name}}", "",
             "Open Reputation > Reviews in the Pool Profits app to read it and reply publicly, then follow up personally "
             "(M15) if you know who it is."]
    return [*[alert_email(to, subj, lines) for to in EMAILS],
            alert_sms_user("⚠️ New Google review of 3 stars or less - The Pool Keepers\n\nReviewer: {{contact.name}}\n\n"
                           "Open Reputation > Reviews in the Pool Profits app to read it and reply.")]


def winback_steps(ids: dict) -> list:
    return [wait(45, "Wait 45 days after Skimmer marks the customer Inactive (weekdays 9-5)"),
            guard("Still inactive / no opt-out?", ["do not remarket", *NEVER],
                  [sms("Win-back text (WORDING PENDING - Nathan)", WINBACK)], need=[INACTIVE])]


def stop_steps(ids: dict) -> list:
    # reply, answered call (in/out) or card Won/Lost: the lead is being worked → stop M3-M5 and M6-M7 (M6-M7 also has
    # stop-on-reply). Removing "quote followup active" lets a later quote start its own follow-ups.
    return [add_tags([ENGAGED]), stop([ids["lead"], ids["quote"]], "lead + quote follow-ups (M3-M7)"),
            rm_tags([Q_ACTIVE])]


def router_steps(ids: dict) -> list:
    stop_leads = stop([ids["lead"]], "lead follow-ups (M3-M5)")
    stop_quotes = stop([ids["quote"], ids["m17"]], "quote follow-ups (M6-M7, M17)")
    approved = [add_tags([Q_APPROVED]), rm_tags([Q_ACTIVE]), stop_leads, stop_quotes,
                IF("One-time job of a CRM lead?",
                   [("One-time job", "and", [note("JobCreatedFromQuote"), has(NEW_LEAD), lacks(WEEKLY)],
                     [add_tags([ONETIME]), card("onetime", "Won - One Time")])], "No")]
    sent = [add_tags([Q_SENT]), stop_leads,
            IF("Start quote follow-ups?",
               [("Open lead quote", "and", [lacks(CUSTOMER), lacks(Q_ACTIVE), *[lacks(t) for t in NEVER]],
                 [add_to(ids["quote"], "M6-M7"), add_to(ids["m17"], "M17 (90 days)")])], "Customer / already running")]
    weekly = [add_tags([WEEKLY]), rm_tags([Q_ACTIVE]), stop_leads, stop([ids["quote"]], "quote follow-ups (M6-M7)"),
              IF("CRM lead?", [("CRM lead", "and", [has(NEW_LEAD)],
                                [card("weekly", "Won - Weekly"), add_to(ids["weekly"], "M12-M13 (90 days)")])],
                 "Existing customer")]
    # work orders are also routine for weekly customers (quarterly filter clean): only stop an open quote follow-up;
    # the one-time card move rides on JobCreatedFromQuote (how quote-approved jobs show up in the real notes)
    workorder = [IF("Quote follow-up running?", [("Running", "and", [has(Q_ACTIVE)],
                                                    [rm_tags([Q_ACTIVE]), stop([ids["quote"]], "quote follow-ups (M6-M7)")])],
                    "No")]
    finished = [IF("Finished one-time job of a CRM lead?",
                   [("One-time job", "and", [has(ONETIME), lacks(WEEKLY)],
                     [add_to(ids["onetime"], "M13 (3 days)")])], "No")]
    inactive = [add_tags([INACTIVE]), stop([ids["weekly"]], "check-in/review (M12-M13)"),
                add_to(ids["winback"], "win-back (45 days)"),
                IF("CRM lead with a card?", [("Has card", "and", [has(NEW_LEAD)], [card("lost", "Lost", "lost")])],
                   "No card")]
    active = [rm_tags([INACTIVE]), stop([ids["winback"]], "win-back")]
    copy_ = ("update_contact_field", "Copy note text", {
        "type": "update_contact_field", "actionType": "update_field_data",
        "fields": [{"field": NOTE_FIELD, "value": "{{note.body}}", "title": "Skimmer Last Note", "type": "text",
                    "date": ""}]})
    return [copy_, IF("Which Skimmer event?", [
        ("Quote approved", "or", [note("QuoteApproved"), note("JobCreatedFromQuote")], approved),
        ("Quote sent", "or", [note("QuoteSent")], sent),
        ("Weekly route added", "and", [note("RouteAssignmentAdded"), note("with no end")], weekly),
        ("Work order scheduled", "or", [note("WorkOrderScheduled")], workorder),
        ("Job finished", "or", [note("JobCompleted"), note("WorkOrderFinished")], finished),
        ("Customer inactive", "or", [note("changed to Inactive")], inactive),
        ("Customer active again", "or", [note("changed to Active"), note("CustomerRouteReactivated")], active),
    ], "Other note")]


def T(type_: str, name: str, conditions: list, master: str = "highlevel") -> dict:
    return {"type": type_, "name": name, "masterType": master, "schedule_config": {}, "conditions": conditions}


def call_trig(direction: str) -> dict:
    return T("call_status", f"Answered call ({direction})", [
        {"operator": "==", "field": "message.direction", "value": direction, "title": "Call Direction", "type": "select"},
        {"operator": "contains-any", "field": "call_status", "value": ["completed"], "title": "Call status",
         "type": "multiselect"}])


def stage_trig(stage: str, label: str) -> dict:
    return T("pipeline_stage_updated", f"Card moved to {label}", [
        {"operator": "==", "field": "opportunity.pipelineId", "value": PIPE, "title": "In pipeline", "type": "select"},
        {"operator": "==", "field": "opportunity.pipelineStageId", "value": ST[stage], "title": "Pipeline stage",
         "type": "select"}])


CARD_TRIGS = [("weekly", "Won - Weekly"), ("onetime", "Won - One Time"), ("build", "Won - Construction"), ("lost", "Lost")]

# key: (steps builder, triggers, allowMultiple, stopOnResponse)
FLOWS = {
    "lead": (lead_steps, [T("contact_tag", "Tag new lead added", [
        {"operator": "index-of-true", "field": "tagsAdded", "value": NEW_LEAD, "title": "Tag Added", "type": "select",
         "id": "tag-added"}])], False, True),
    "quote": (quote_steps, [], True, True),
    "m17": (m17_steps, [], False, False),
    "weekly": (weekly_steps, [], False, False),
    "onetime": (onetime_steps, [], False, False),
    "winback": (winback_steps, [], True, False),
    "review": (review_steps, [T("reputation_review_received", "New review 3 stars or less", [
        {"operator": "<=", "field": "review.rating", "value": 3, "title": "Review Rating", "type": "numerical",
         "id": "review.rating"}], "internal")], True, False),
    "stop": (stop_steps, [T("customer_reply", "Contact replied (any channel)", []), call_trig("inbound"),
                          call_trig("outbound"), *[stage_trig(s, l) for s, l in CARD_TRIGS]], True, False),
    "router": (router_steps, [T("note_add", "Note Added", [])], True, False),
}
ORDER = ["lead", "quote", "m17", "weekly", "onetime", "winback", "review", "stop", "router"]


# ── API ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def call(a: Agency, *args, **kw):
    """a.call with a few retries on 5xx (the backend answered 503 'upstream connect error' a few times on 17/12)."""
    for attempt in range(4):
        try:
            return a.call(*args, **kw)
        except GHLError as e:
            if e.status < 500 or attempt == 3:
                raise
            time.sleep(8)


def backup(name: str, data) -> None:
    BDIR.mkdir(parents=True, exist_ok=True)
    (BDIR / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(data))


def ensure_tags(a: Agency) -> list[str]:
    have = {t["name"].lower() for t in a.tags(LOC)}
    made = []
    for t in TAGS:
        if t.lower() in have:
            continue
        for attempt in range(3):
            try:
                a.call("POST", BACKEND, f"/workflow/{LOC}/tags/create", body={"tag": t})
                made.append(t)
                break
            except GHLError as e:
                if e.status == 409:
                    break
                if e.status < 500 or attempt == 2:
                    raise
                time.sleep(5)
    have = {t["name"].lower() for t in a.tags(LOC)}
    left = [t for t in TAGS if t.lower() not in have]
    if left:
        sys.exit(f"tags faltando: {left}")
    return made


def put_draft(a: Agency, wid: str, name: str, version: int, steps: list[dict], allow: bool, stop_reply: bool) -> None:
    live = a.workflow(LOC, wid)
    if live.get("status") != "draft":
        sys.exit(f"RECUSADO: {name} ({wid}) não está em draft ({live.get('status')})")
    backup(f"workflow-{wid}", {"workflow": live, "triggers": a.triggers(LOC, wid)})
    call(a, "PUT", BACKEND, f"/workflow/{LOC}/{wid}", body={
        "name": name, "version": version, "status": "draft", "allowMultiple": allow, "stopOnResponse": stop_reply,
        "workflowData": {"templates": steps}})


def create(a: Agency, key: str, ids: dict) -> str:
    builder, trigs, allow, stop_reply = FLOWS[key]
    name = N[key]
    res = call(a, "POST", BACKEND, f"/workflow/{LOC}", body={"name": name, "status": "draft"})
    wid = res.get("id") or res.get("_id")
    ids[key] = wid
    first = None
    tids = []
    # triggers first (inactive while draft), steps next, then point the triggers at the first step
    for trig in trigs:
        link = {"workflowId": wid, "workflow_id": wid, "location_id": LOC,
                "actions": [{"workflow_id": wid, "type": "add_to_workflow"}]}
        t = call(a, "POST", BACKEND, f"/workflow/{LOC}/trigger", body={**trig, **link})
        tids.append((trig, t["id"], link))
    steps = build(builder(ids))
    first = steps[0]["id"]
    put_draft(a, wid, name, 1, steps, allow, stop_reply)
    for trig, tid, link in tids:
        call(a, "PUT", BACKEND, f"/workflow/{LOC}/trigger/{tid}", body={**trig, **link, "targetActionId": first, "id": tid})
    return wid


def update(a: Agency, key: str, ids: dict) -> None:
    builder, trigs, allow, stop_reply = FLOWS[key]
    wid = ids[key]
    live_trigs = a.triggers(LOC, wid)
    steps = build(builder(ids))
    live = a.workflow(LOC, wid)
    put_draft(a, wid, N[key], live.get("version", 1), steps, allow, stop_reply)
    for t in live_trigs:
        if t.get("targetActionId") != steps[0]["id"]:
            body = {k: t[k] for k in ("type", "name", "masterType", "schedule_config", "conditions") if k in t}
            link = {"workflowId": wid, "workflow_id": wid, "location_id": LOC, "targetActionId": steps[0]["id"],
                    "actions": [{"workflow_id": wid, "type": "add_to_workflow"}], "id": t["id"]}
            call(a, "PUT", BACKEND, f"/workflow/{LOC}/trigger/{t['id']}", body={**body, **link})


def ours(a: Agency) -> dict:
    by_name = {w["name"]: w for w in a.workflows(LOC)}
    return {k: by_name[n] for k, n in N.items() if n in by_name}


def verify(a: Agency) -> int:
    bad = 0
    found = ours(a)
    for key in ORDER:
        if key not in found:
            print(f"✗ {N[key]}: não existe")
            bad += 1
            continue
        w = a.workflow(LOC, found[key]["id"])
        tpl = w["workflowData"]["templates"]
        byid = {s["id"]: s for s in tpl}
        errs = []
        for s in tpl:
            nxt = s.get("next")
            for n in (nxt if isinstance(nxt, list) else [nxt] if nxt else []):
                if n not in byid:
                    errs.append(f"next inexistente em {s['name']}")
                elif byid[n].get("parentKey") != s["id"]:
                    errs.append(f"parentKey de {byid[n]['name']} ≠ {s['name']}")
            if s["type"] in ("add_to_workflow", "remove_from_workflow"):
                ref = s["attributes"].get("workflow_id")
                for r in ref if isinstance(ref, list) else [ref]:
                    if r not in {f["id"] for f in found.values()}:
                        errs.append(f"{s['name']} aponta para {r} (não é nosso)")
            if s["type"] == "sms" and not (s["attributes"].get("body") or s["attributes"].get("template_id")):
                errs.append(f"SMS vazio {s['name']}")
        trigs = a.triggers(LOC, w["id"])
        if w["status"] != "draft":
            errs.append(f"STATUS {w['status']}")
        # trigger created on a draft flow reads active: true and can't be switched off; tested 11/2026 with a ZZ copy:
        # a draft flow does NOT enroll anyone anyway (docs/execucao-2026-10-27-clearpool-dash.md)
        if trigs and any(t.get("targetActionId") not in byid for t in trigs):
            errs.append("gatilho sem targetActionId válido")
        bad += bool(errs)
        print(f"{'✗' if errs else '✓'} {w['name']} {w['id']} {w['status']} · re-entry {w.get('allowMultiple')} · stop on "
              f"reply {w.get('stopOnResponse')} · {len(tpl)} passos · gatilhos {[t['type'] for t in trigs]}"
              + (f"\n   {errs}" if errs else ""))
    return bad


ALERT_FLOWS = {"bc095a96-9358-47c5-841d-2ac28241cb6c", "4f8f3872-dfa9-48c5-9274-5fa26b9ef7b8",
               "69186829-6fd8-4d63-b185-8325f05f5a66", "df20a418-3dcf-44f9-9f09-9be11e2c72a4",
               "51a3628b-8e18-47c6-8aa3-6b9f116ceb8b", "c4f01a5b-9930-43b2-b918-346b923bc718"}


def alerts(a: Agency) -> None:
    """Lead-alert flows: where the new recipients go. Published = listed only (never edited); draft = could be added."""
    for wid in sorted(ALERT_FLOWS):
        w = a.workflow(LOC, wid)
        steps = [s for s in w["workflowData"]["templates"] if s["type"] == "internal_notification"]
        where = [f"{s['name']} ({s['attributes'].get('type')} → {(s['attributes'].get(s['attributes'].get('type')) or {}).get('userType')})"
                 for s in steps] or ["(sem aviso interno: só cria o card)"]
        print(f"{w['status']:9} {w['name']} {wid}: {where}")


def plan(a: Agency) -> None:
    found = ours(a)
    ids = {k: (found[k]["id"] if k in found else f"<{k}>") for k in N}
    have = {t["name"].lower() for t in a.tags(LOC)}
    print("tags a criar:", [t for t in TAGS if t.lower() not in have] or "nenhuma")
    for key in ORDER:
        builder, trigs, allow, stop_reply = FLOWS[key]
        steps = build(builder(ids))
        state = f"existe {found[key]['id']} ({found[key]['status']})" if key in found else "NOVO (draft)"
        print(f"\n■ {N[key]} — {state} · re-entry {allow} · stop on reply {stop_reply}")
        print("  gatilhos:", [t["name"] for t in trigs] or "nenhum (entra pelo Router)")
        for s in steps:
            depth = 0
            p = s.get("parent")
            byid = {x["id"]: x for x in steps}
            while p:
                depth += 1
                p = byid[p].get("parent") if p in byid else None
            if s["type"] == "if_else" and s.get("nodeType") != "condition-node":
                print("  " + "  " * depth + f"[{s['name']}]")
            else:
                print("  " + "  " * depth + f"- {s['type']}: {s['name']}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--update", action="store_true", help="with --apply: rebuild steps of our existing DRAFT flows")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--alerts", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    a = Agency()
    if a.location(LOC)["name"] != "The Pool Keepers":
        sys.exit("token errado (GHL_AGENCY=burchtech)")
    if args.alerts:
        alerts(a)
        return 0
    if args.verify:
        return 1 if verify(a) else 0
    if not args.apply:
        plan(a)
        return 0
    print("tags criadas:", ensure_tags(a))
    found = ours(a)
    for k, w in found.items():
        if w["status"] != "draft":
            sys.exit(f"RECUSADO: {N[k]} está {w['status']} — não mexo em fluxo publicado")
    ids = {k: w["id"] for k, w in found.items()}
    # every flow must exist before the Router/Stop reference them: create the missing ones first with their steps
    # (targets don't reference others), then Stop, then Router
    for key in ORDER:
        if key not in ids:
            ids[key] = create(a, key, ids)
            print("criado:", N[key], ids[key])
        elif args.update:
            update(a, key, ids)
            print("atualizado:", N[key], ids[key])
        else:
            print("já existe:", N[key], ids[key])
    time.sleep(5)
    return 1 if verify(a) else 0


if __name__ == "__main__":
    raise SystemExit(main())
