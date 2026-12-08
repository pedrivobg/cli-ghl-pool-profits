#!/usr/bin/env python3
"""Internal team dashboard: one daily read-only pass over every active client account (ClickUp 86bd0jxy6, Val 12/11).

Per account (inactive accounts in config/inactive_accounts.json and non-client accounts skipped):
  leads       new cards in the last 1/3/7/30 days, by source (Google Ads, LSA, Website & GBP, Meta, other lines, unknown),
              plus a 30-day daily series. Source = the card's contact tags first, then the card's `source`.
  ads         account runs Google Ads = a Google Ads lead in the last 30 days (or googleAdwordsId set);
              alert when such an account has 0 Google Ads leads in 3 days.
  crm         cards moved in 7 days; Won in 1/7/30 days (names of the last 7 days) and last Won;
              open cards sitting 3+ days in the same stage (stage list), and how many of those are still in New Lead.
  team        conversations in 7 days, how many had a message typed by the team (lastManualMessageDate), last typed
              message, texts whose last message is the customer's (unanswered).
  health      pp_call_check ERRO lines (a line that rings nobody), failed outbound SMS in 7 days (A2P; benign carrier
              codes 30003-30006 left out).

    python3 scripts/pp_team_dashboard.py                 # all agencies in config/team_dashboard.json → reports/team-dashboard/
    python3 scripts/pp_team_dashboard.py --only Southern # one account, printed
    python3 scripts/pp_team_dashboard.py --summary       # also print the short daily summary (ClickUp text)

Output: reports/team-dashboard/<YYYY-MM-DD>.json and latest.json ({generated, accounts[], alerts[]}), and page.json:
the one file the team page reads (artifact "Pool Profits Team Dashboard"; daily upload steps in docs/team-dashboard.md).
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
from _common import load_dotenv  # noqa: E402

load_dotenv()
from cli_anything.gohighlevel.utils.agency import SERVICES, Agency, match_location  # noqa: E402
from pp_call_check import SKIP as CALL_SKIP, check as call_check  # noqa: E402
from pp_response_check import CALLS, DONE, NOT_CLIENT, SKIP as SPAM_TAGS  # noqa: E402

OUT = os.path.join(ROOT, "reports", "team-dashboard")
# cards I created after the fact (config/retro_cards.json, Pool Palooza callers 8/12) are not new leads that day
RETRO = set(json.load(open(os.path.join(ROOT, "config", "retro_cards.json")))["ids"]) \
    if os.path.exists(os.path.join(ROOT, "config", "retro_cards.json")) else set()
CONF = json.load(open(os.path.join(ROOT, "config", "team_dashboard.json")))
INACTIVE = set(json.load(open(os.path.join(ROOT, "config", "inactive_accounts.json")))["accounts"])
BENIGN = {"30003", "30004", "30005", "30006"}
NOT_CLIENT_PARTS = ("test", "snapshot", "sample", "master", "billing only", "portal", "franchising", "hq", "marketplace",
                    "(sales)")
# source buckets, first match wins (tags are lowercase; card `source` checked with the same words)
SOURCES = [("Google Ads", ("adwords", "google ads", "ppc", "gclid", "google lead form")),
           ("LSA", ("lsa", "local services")),
           ("Website & GBP", ("website", "gbp", "google business", "chat widget", "organic")),
           ("Meta", ("facebook", "instagram", "meta")),
           ("Other lines", ("angi", "yelp", "truck", "nextdoor", "thumbtack", "referral", "customer service"))]
FINAL = ("won", "lost", "closed", "complete", "customer", "archive", "dead", "not a fit", "not qualified", "unqualified", "disqualif", "spam", "recurring", "active")
DAY = 86400
CT = dt.timezone(dt.timedelta(hours=-6))  # team's clock (Central, winter) for day buckets


def ms(iso: str | None) -> float:
    if not iso:
        return 0
    try:
        return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000
    except ValueError:
        return 0


def source_of(op: dict) -> str:
    tags = [t.lower() for t in ((op.get("contact") or {}).get("tags") or [])]
    src = (op.get("source") or "").lower()
    if {"spam", "dnd", "spam contact", "zz test"} & set(tags):
        return "Spam"
    if any("import" in t or t == "quickbooks" for t in tags) or src == "quickbooks":
        return "Import"
    for hay in (" | ".join(tags), src):
        for name, words in SOURCES:
            if any(w in hay for w in words):
                return name
    if "inbound call" in tags or "inbound call" in src or "missed call" in tags:
        return "Calls (line not tagged)"
    return "Unknown"


EN = [("linha ", "line "), ("passo ", "step "), (" não toca ninguém (sem usuário/número)", " rings nobody (no user/number)"),
      (" toca usuário que não é da conta", " rings a user from another account"), ("gatilho ouve número que não é da conta",
      "trigger listens to another account's number"), ("aponta para workflow inexistente", "points to a missing workflow"),
      ("' está em ", "' is "), ("workflow ", "workflow ")]


def en(text: str) -> str:
    for pt, eng in EN:
        text = text.replace(pt, eng)
    return text


def retry(f, *a, **k):
    for i in range(4):
        try:
            return f(*a, **k)
        except Exception:  # noqa: BLE001
            if i == 3:
                raise
            time.sleep(2 * (i + 1))


def opps(a: Agency, lid: str, since_ms: float) -> list[dict]:
    """Cards newest first; stop paging once past the window AND past 300 cards (open stuck cards can be older)."""
    out, page = [], 1
    while page <= 20:
        r = retry(a.call, "GET", SERVICES, "/opportunities/search",
                  params={"location_id": lid, "limit": 100, "page": page, "order": "added_desc"})
        rows = r.get("opportunities", [])
        out += rows
        if len(rows) < 100 or (ms(rows[-1].get("createdAt")) < since_ms and len(out) >= 300):
            break
        page += 1
    return out


def opps_by(a: Agency, lid: str, extra: dict, pages: int = 5) -> list[dict]:
    """Every card matching a filter (one stage, or status=won), not limited by the newest-cards cap."""
    out = []
    for page in range(1, pages + 1):
        r = retry(a.call, "GET", SERVICES, "/opportunities/search",
                  params={"location_id": lid, "limit": 100, "page": page, **extra})
        rows = r.get("opportunities", [])
        out += rows
        if len(rows) < 100:
            break
    return out


def crm(a: Agency, lid: str, now: float) -> dict:
    pipes = retry(a.pipelines, lid)
    # only lead pipelines count ("Pool Leads", "1. Leads"...): "Pricing Update", "Hiring", "Customer Service" are not leads
    lead_pipes = [p for p in pipes if "lead" in p["name"].lower()] or pipes
    stage = {s["id"]: (p["name"], i, s["name"]) for p in lead_pipes for i, s in enumerate(p.get("stages", []))}
    won_ids = {sid for sid, (_, _, sn) in stage.items() if "won" in sn.lower()}
    by_id = {o["id"]: o for o in opps(a, lid, now - 31 * DAY * 1000)}
    # won and first-stage cards fetched on their own so older cards past the newest-cards cap still count
    extra = [o for sid in won_ids for o in opps_by(a, lid, {"pipeline_stage_id": sid})]
    extra += opps_by(a, lid, {"status": "won"})
    extra += [o for p in lead_pipes if p.get("stages") for o in opps_by(a, lid, {"pipeline_stage_id": p["stages"][0]["id"], "status": "open"})]
    for o in extra:
        by_id.setdefault(o["id"], o)
    ops = [o for o in by_id.values() if o.get("pipelineStageId") in stage]
    leads = {k: collections.Counter() for k in (1, 3, 7, 30)}
    daily, skipped, prev7, lead_list = collections.Counter(), collections.Counter(), 0, []
    # cards with no source created in a burst (15+ in the same hour) = a list import or campaign, not leads
    burst = collections.Counter((o.get("createdAt") or "")[:13] for o in ops if not o.get("source"))

    def kind(o: dict) -> str:
        if o.get("id") in RETRO:
            return "Import"
        src = source_of(o)
        if src == "Unknown" and not o.get("source") and burst[(o.get("createdAt") or "")[:13]] >= 15:
            return "Import"
        return src
    for o in ops:
        t = ms(o.get("createdAt"))
        age = (now - t) / 1000 / DAY
        if age > 30:
            continue
        src = kind(o)
        if src in ("Import", "Spam"):
            skipped[src] += 1
            continue
        for k in leads:
            if age <= k:
                leads[k][src] += 1
        if 7 < age <= 14:
            prev7 += 1
        if age <= 14:
            pn, si, sn = stage.get(o.get("pipelineStageId"), ("?", -1, "?"))
            entered = ((o.get("stageTime") or {}).get("currentStage") or {}).get("enteredAt") or t
            lead_list.append({"name": o.get("name") or "?", "contact": o.get("contactId"), "opp": o.get("id"),
                              "source": src, "stage": sn, "first_stage": si == 0, "pipeline": pn,
                              "status": o.get("status") or "open", "value": o.get("monetaryValue") or 0,
                              "created": o.get("createdAt"), "stage_days": int((now - entered) / 1000 / DAY)})
        daily[dt.datetime.fromtimestamp(t / 1000, CT).strftime("%Y-%m-%d") + "|" + src] += 1
    wins = []
    for o in ops:
        if o.get("pipelineStageId") in won_ids or o.get("status") == "won":
            when = o.get("lastStageChangeAt") if o.get("pipelineStageId") in won_ids else o.get("lastStatusChangeAt")
            wins.append((ms(when), o.get("name") or "?", o.get("monetaryValue") or 0, source_of(o), o.get("contactId")))
    wins.sort(reverse=True)
    moved = sum(1 for o in ops if (now - ms(o.get("lastStageChangeAt"))) <= 7 * DAY * 1000
                and (o.get("lastStageChangeAt") or "")[:16] != (o.get("createdAt") or "")[:16])
    stuck, new_stuck, recent_new, stuck_list = collections.Counter(), 0, 0, []
    for o in ops:
        if (o.get("status") or "open") != "open" or o.get("pipelineStageId") not in stage:
            continue
        pn, i, sn = stage[o["pipelineStageId"]]
        if any(w in sn.lower() for w in FINAL):
            continue
        entered = ((o.get("stageTime") or {}).get("currentStage") or {}).get("enteredAt") or ms(o.get("lastStageChangeAt")) \
            or ms(o.get("createdAt"))
        days = (now - entered) / 1000 / DAY
        if days < 3:
            continue
        stuck[sn] += 1
        if i == 0:
            new_stuck += 1
            recent_new += kind(o) not in ("Import", "Spam") and (now - ms(o.get("createdAt"))) <= 14 * DAY * 1000
        stuck_list.append({"name": o.get("name") or "?", "stage": sn, "days": int(days), "contact": o.get("contactId"),
                           "new_lead": i == 0})
    stuck_list.sort(key=lambda x: x["days"])
    day = lambda k: sum(1 for w in wins if (now - w[0]) <= k * DAY * 1000)  # noqa: E731
    return {
        "leads": {str(k): dict(v.most_common()) for k, v in leads.items()},
        "leads_total": {str(k): sum(v.values()) for k, v in leads.items()},
        "daily": dict(sorted(daily.items())),
        "skipped_30d": dict(skipped),
        "moved_7d": moved,
        "won": {"1": day(1), "7": day(7), "30": day(30)},
        "won_recent": [{"name": n, "value": v, "source": s,
                        "date": dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime("%Y-%m-%d")}
                       | {"contact": c}
                       for t, n, v, s, c in wins if (now - t) <= 7 * DAY * 1000],
        "last_won": dt.datetime.fromtimestamp(wins[0][0] / 1000, dt.timezone.utc).strftime("%Y-%m-%d") if wins and wins[0][0] else None,
        "stuck": sum(stuck.values()), "stuck_by_stage": dict(stuck.most_common()), "stuck_new_lead": new_stuck,
        "new_lead_recent": recent_new,
        "stuck_oldest": stuck_list[-5:][::-1],
        "stuck_list": stuck_list[::-1][:60],
        "leads_prev7": prev7,
        "lead_list": sorted(lead_list, key=lambda x: x["created"] or "", reverse=True)[:80],
        "cards": len(ops),
    }


def team(a: Agency, lid: str, now: float, sms_convs: int) -> dict:
    since = now - 7 * DAY * 1000
    rows, after = [], None
    for _ in range(10):  # page back until past 7 days (busy accounts have 200+ conversations a week)
        p = {"locationId": lid, "limit": 100, "sort": "desc", "sortBy": "last_message_date"}
        if after:
            p["startAfterDate"] = after
        page = retry(a.call, "GET", SERVICES, "/conversations/search", params=p).get("conversations", [])
        rows += page
        if len(page) < 100 or (page[-1].get("lastMessageDate") or 0) < since:
            break
        after = page[-1].get("lastMessageDate")
    convs, human, waiting, last_manual, outbound = 0, 0, [], 0, []
    for c in {c["id"]: c for c in rows}.values():
        last_manual = max(last_manual, c.get("lastManualMessageDate") or 0)
        if (c.get("lastMessageDate") or 0) < since:
            continue
        if SPAM_TAGS & {t.lower() for t in (c.get("tags") or [])} or c.get("lastMessageType") == "TYPE_REVIEW":
            continue
        convs += 1
        if (c.get("lastManualMessageDate") or 0) >= since:
            human += 1
        if c.get("lastMessageType") in ("TYPE_SMS",) or c.get("lastMessageDirection") == "outbound":
            outbound.append(c)
        # texts only (SMS, chat, social DMs): emails are mostly newsletters, invoices and sales pitches
        if c.get("lastMessageDirection") == "inbound" and c.get("contactId") and c.get("lastMessageType") not in CALLS \
                and "EMAIL" not in (c.get("lastMessageType") or ""):
            body = (c.get("lastMessageBody") or "").strip().lower()
            # form submissions shown in the feed and tapback reactions ("Liked “…”") are not texts to answer
            if not body or (body.startswith(DONE) and len(body) < 40) or body.startswith(("form submitted", "liked “",
                                                                                          "loved “", "liked \"")):
                continue
            hours = (now - c["lastMessageDate"]) / 3600000
            waiting.append({"name": c.get("fullName") or c.get("phone") or "?", "hours": int(hours), "contact": c.get("contactId"),
                            "conv": c.get("id"), "text": (c.get("lastMessageBody") or "")[:120]})
    # failed outbound SMS, last 7 days, newest conversations only (keeps the daily run light)
    failed, sent, codes, failed_list = 0, 0, collections.Counter(), []
    for c in outbound[:sms_convs]:
        try:
            m = retry(a.call, "GET", SERVICES, f"/conversations/{c['id']}/messages", params={"limit": 20})
        except Exception:  # noqa: BLE001
            continue
        for x in (m.get("messages") or {}).get("messages", []):
            if x.get("type") != 2 or x.get("direction") != "outbound" or ms(x.get("dateAdded")) < since:
                continue
            sent += 1
            if x.get("status") in ("failed", "undelivered"):
                err = str(x.get("error") or (x.get("meta") or {}).get("error") or "")
                code = (re.search(r"(\d{5})", err) or [None, "?"])[1]
                if code not in BENIGN:
                    failed += 1
                    codes[code] += 1
                    failed_list.append({"name": c.get("fullName") or c.get("phone") or "?", "contact": c.get("contactId"),
                                        "conv": c.get("id"), "code": code, "date": (x.get("dateAdded") or "")[:10],
                                        "error": err[:120]})
    return {"convs_7d": convs, "human_7d": human, "waiting": sorted(waiting, key=lambda w: -w["hours"]),
            "last_manual": dt.datetime.fromtimestamp(last_manual / 1000, dt.timezone.utc).strftime("%Y-%m-%d") if last_manual else None,
            "sms_checked": sent, "sms_failed": failed, "sms_codes": dict(codes), "sms_failed_list": failed_list[:20]}


def one(a: Agency, loc: dict, now: float, others: dict, sms_convs: int) -> dict:
    row = {"id": loc["id"], "name": loc["name"], "agency": os.environ.get("GHL_AGENCY") or "poolprofits"}
    try:
        row.update(crm(a, loc["id"], now))
    except Exception as e:  # noqa: BLE001
        row["error_crm"] = str(e)[:160]
    try:
        row.update(team(a, loc["id"], now, sms_convs))
    except Exception as e:  # noqa: BLE001
        row["error_team"] = str(e)[:160]
    try:
        since = dt.datetime.fromtimestamp(now / 1000 - DAY, dt.timezone.utc).strftime("%Y-%m-%d")
        row["calls"] = [en(m) for lvl, m in retry(call_check, a, loc, since, others) if lvl == "ERRO"]
    except Exception as e:  # noqa: BLE001
        row["calls"] = []
        row["error_calls"] = str(e)[:160]
    g30 = (row.get("leads", {}).get("30") or {}).get("Google Ads", 0)
    row["ads"] = bool(g30 or loc.get("googleAdwordsId"))
    row["ads_leads_3d"] = (row.get("leads", {}).get("3") or {}).get("Google Ads", 0)
    return row


def collect(only: list[str] | None, sms_convs: int) -> list[dict]:
    a = Agency()
    locs = a.locations()
    agency = os.environ.get("GHL_AGENCY") or "poolprofits"
    keep = CONF.get("agencies", {}).get(agency, {}).get("only")
    if only:
        targets = [match_location(locs, o) for o in only]
    else:
        targets = [l for l in locs if l["id"] not in INACTIVE and l["id"] not in CALL_SKIP
                   and l["name"].strip().lower() not in NOT_CLIENT
                   and not any(p in l["name"].lower() for p in NOT_CLIENT_PARTS)
                   and (not keep or any(k.lower() in l["name"].lower() for k in keep))]
    others = {l["name"].lower().split(" pool")[0].strip(): l["name"] for l in locs
              if len(l["name"].lower().split(" pool")[0].strip()) >= 6 and l["id"] not in CALL_SKIP}
    others = {k: v for k, v in others.items() if k not in ("pool profits", "snapshot", "master")}
    now = time.time() * 1000
    with ThreadPoolExecutor(5) as ex:
        rows = list(ex.map(lambda l: one(a, l, now, others, sms_convs), sorted(targets, key=lambda l: l["name"])))
    return rows


def alerts(rows: list[dict]) -> list[dict]:
    out = []
    add = lambda lvl, acc, kind, msg: out.append({"level": lvl, "account": acc, "kind": kind, "text": msg})  # noqa: E731
    for r in rows:
        n = r["name"]
        for c in r.get("calls", []):
            known = next((k for k in CONF.get("known", []) if k["account"].lower() in n.lower() and k["text"] in c), None)
            add("info" if known else "urgent", n, "calls", f"Phone line: {c}" + (f" (known: {known['why']})" if known else ""))
        for k in ("error_crm", "error_team", "error_calls"):
            if r.get(k):
                add("check", n, "read", f"Couldn't read ({k[6:]}): {r[k][:90]}")
        if r.get("cards", 1) == 0 and r.get("convs_7d", 1) == 0:
            add("info", n, "live", "Not live yet: no cards and no conversations")
        if r.get("sms_failed"):
            add("urgent" if r["sms_failed"] >= 3 else "check", n, "sms",
                f"{r['sms_failed']} {'text' if r['sms_failed'] == 1 else 'texts'} failed to send in 7 days"
                + (lambda cs: f" (error {', '.join(cs)})" if cs else "")([c for c in r.get('sms_codes', {}) if c and c != '?']))
        g30 = (r.get("leads", {}).get("30") or {}).get("Google Ads", 0)
        if g30 >= 7 and r.get("ads_leads_3d", 0) == 0:  # ~2+ expected in 3 days at its own 30-day pace
            add("check", n, "ads", f"No Google Ads leads in 3 days ({g30} in the last 30)")
        for w in r.get("won_recent", []):
            if w["date"] >= (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).strftime("%Y-%m-%d"):
                add("win", n, "won", f"Won: {w['name']}" + (f" (${w['value']:,.0f})" if w.get("value") else ""))
        if len(r.get("waiting", [])) >= 2:
            add("check", n, "texts", f"{len(r['waiting'])} texts waiting for a reply (oldest {r['waiting'][0]['hours'] // 24 if r['waiting'][0]['hours'] >= 48 else r['waiting'][0]['hours']} {'days' if r['waiting'][0]['hours'] >= 48 else 'h'})")
        if r.get("new_lead_recent", 0) >= 3:
            add("check", n, "crm", f"{r['new_lead_recent']} leads from the last 2 weeks still in New Lead after 3 days")
        if r.get("convs_7d", 0) >= 5 and r.get("human_7d", 0) == 0:
            add("check", n, "team", f"No message typed by the team in 7 days ({r['convs_7d']} conversations)")
    order = {"urgent": 0, "check": 1, "win": 2, "info": 3}
    return sorted(out, key=lambda x: (order[x["level"]], x["account"]))


APPS = {"poolprofits": "https://app.poolprofits.com", "poolduck": "https://portal.poolduck.com"}


def page_data(data: dict) -> dict:
    """Everything the public team dashboard (site/team-dashboard/index.html) draws, in one JSON."""
    src_keys = [n for n, _ in SOURCES] + ["Calls (line not tagged)", "Unknown"]
    start = (dt.datetime.now(CT) - dt.timedelta(days=29)).date()
    days = [(start + dt.timedelta(days=i)).isoformat() for i in range(30)]
    by_acc = collections.defaultdict(list)
    for x in data["alerts"]:
        by_acc[x["account"]].append({"level": x["level"], "kind": x["kind"], "text": x["text"]})
    accounts, daily = [], collections.Counter()
    for r in data["accounts"]:
        al = by_acc.get(r["name"], [])
        live = not (r.get("cards", 1) == 0 and r.get("convs_7d", 1) == 0)
        lv = {x["level"] for x in al}
        status = "notlive" if not live else "urgent" if "urgent" in lv else "check" if "check" in lv else "ok"
        per_day = collections.Counter()
        for k, v in (r.get("daily") or {}).items():
            d, src = k.split("|", 1)
            daily[(d, src)] += v
            per_day[d] += v
        lt = r.get("leads_total", {})
        accounts.append({
            "id": r["id"], "name": r["name"].strip(), "agency": r["agency"], "app": APPS.get(r["agency"], APPS["poolprofits"]),
            "status": status, "alerts": al,
            "leads": {k: lt.get(k, 0) for k in ("1", "3", "7", "30")}, "prev7": r.get("leads_prev7", 0),
            "src7": r.get("leads", {}).get("7", {}), "src30": r.get("leads", {}).get("30", {}),
            "gads3": (r.get("leads", {}).get("3") or {}).get("Google Ads", 0),
            "gads30": (r.get("leads", {}).get("30") or {}).get("Google Ads", 0),
            "won": r.get("won", {}), "last_won": r.get("last_won"), "wins": r.get("won_recent", []),
            "moved7": r.get("moved_7d", 0), "stuck": r.get("stuck", 0), "stuck_by_stage": r.get("stuck_by_stage", {}),
            "nl_recent": r.get("new_lead_recent", 0), "nl_backlog": r.get("stuck_new_lead", 0),
            "stuck_list": r.get("stuck_list", []), "lead_list": r.get("lead_list", []),
            "waiting": r.get("waiting", []), "convs7": r.get("convs_7d", 0), "team7": r.get("human_7d", 0),
            "last_team": r.get("last_manual"), "sms_failed": r.get("sms_failed", 0), "sms_codes": r.get("sms_codes", {}),
            "sms_failed_list": r.get("sms_failed_list", []), "sms_checked": r.get("sms_checked", 0),
            "calls": r.get("calls", []), "imported30": (r.get("skipped_30d") or {}).get("Import", 0),
            "spark": [per_day.get(d, 0) for d in days],
            "errors": [r[k] for k in ("error_crm", "error_team", "error_calls") if r.get(k)]})
    return {"generated": data["generated"], "date": data["date"], "sources": src_keys, "days": days,
            "daily": [{"date": d, **{k: daily.get((d, k), 0) for k in src_keys}} for d in days],
            "accounts": accounts}


def summary(data: dict) -> str:
    rows, al = data["accounts"], data["alerts"]
    t = lambda k: sum(r.get("leads_total", {}).get(k, 0) for r in rows)  # noqa: E731
    lines = [f"Daily GHL check, {data['date']}: {len(rows)} accounts. Leads: {t('1')} in 24 h, {t('3')} in 3 days, "
             f"{t('7')} in 7 days. Won in 7 days: {sum(r.get('won', {}).get('7', 0) for r in rows)}."]
    urgent = [x for x in al if x["level"] == "urgent"]
    if urgent:
        lines.append("Urgent:")
        lines += [f"- {x['account']}: {x['text']}" for x in urgent]
    wins = [x for x in al if x["level"] == "win"]
    if wins:
        lines.append("Wins in the last 24 h: " + "; ".join(f"{x['account']} ({x['text'][5:]})" for x in wins))
    chk = [x for x in al if x["level"] == "check"]
    if chk:
        lines.append(f"To look at ({len(chk)}):")
        lines += [f"- {x['account']}: {x['text']}" for x in chk]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", action="append")
    ap.add_argument("--sms-convs", type=int, default=25)
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--page-only", action="store_true", help="rebuild page.json from latest.json (no API calls)")
    args = ap.parse_args()
    if args.page_only:
        data = json.load(open(os.path.join(OUT, "latest.json")))
        data["alerts"] = alerts(data["accounts"])
        with open(os.path.join(OUT, "page.json"), "w") as fh:
            json.dump(page_data(data), fh, ensure_ascii=False)
        print(summary(data) if args.summary else "page.json ok")
        return 0
    if args.child or args.only:
        rows = collect(args.only, args.sms_convs)
        if args.child:
            json.dump(rows, sys.stdout)
            return 0
        print(json.dumps(rows, indent=1, ensure_ascii=False))
        return 0
    rows = collect(None, args.sms_convs)
    for agency in CONF.get("agencies", {}):
        if agency == "poolprofits":
            continue
        env = dict(os.environ, GHL_AGENCY=agency)
        env.pop("GHL_FIREBASE_REFRESH_TOKEN", None)
        p = subprocess.run([sys.executable, __file__, "--child", "--sms-convs", str(args.sms_convs)], env=env,
                           capture_output=True, text=True, timeout=1800)
        if p.returncode == 0:
            rows += json.loads(p.stdout)
        else:
            print(f"{agency}: falhou: {p.stderr.strip()[-200:]}", file=sys.stderr)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3)))
    data = {"generated": now.isoformat(timespec="minutes"), "date": now.strftime("%Y-%m-%d"),
            "accounts": sorted(rows, key=lambda r: r["name"].lower()), "alerts": alerts(rows)}
    os.makedirs(OUT, exist_ok=True)
    for f in (f"{data['date']}.json", "latest.json"):
        with open(os.path.join(OUT, f), "w") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "page.json"), "w") as fh:
        json.dump(page_data(data), fh, ensure_ascii=False)
    print(f"{len(rows)} contas, {len(data['alerts'])} alertas → reports/team-dashboard/{data['date']}.json")
    if args.summary:
        print(summary(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
