#!/usr/bin/env python3
"""Mirror the model sub-account onto a snapshot-based target.

Model = the snapshot master "Snapshot Pool Profits" (Kvdj7o189zlS3caaCNuX) since 21/12 (Pedro: Southern Pool + Outdoors,
the model until then, cancelled and was paused 18/12 → all its workflows went draft). The master has no users: empty
assign/notify-user steps get the target's main user, and the Review Request (draft in the master, no Google place)
keeps the target's status.

    ./.venv/bin/python scripts/pp_mirror.py --target "Bahama Blue"            # plan only
    ./.venv/bin/python scripts/pp_mirror.py --target "Bahama Blue" --apply    # write
    ./.venv/bin/python scripts/pp_mirror.py --target "The Pool Keepers" --apply --no-publish

Reads dump/ for both sides (run pp_dump.py first) and re-reads the live object
before every write; every object written is first saved to backup/<slug>/.

What it does, in order:
  1. Duplicate snapshot workflows (same name loaded twice): keep the oldest, draft the rest.
  2. Pipeline "Pool Leads": add the model's stages that are missing (No Response,
     No Show, Won by service type), rename "🏆 Won" → "🏆 Won - Weekly Pool Service",
     and order like the model. No stage is ever removed.
  3. Templates used by the mirrored workflows: create the missing ones, update text.
  4. CONTENT workflows: steps and triggers copied from the model, every id remapped
     to the target (pipeline, stages, templates, forms, users, workflows).
     "Incoming Call" / "New Lead - Initial SMS" are renamed to their Missed versions,
     and "Answered Incoming Call To Pipeline" is created.
  5. Website Form Fill To Pipeline: steps copied; its form trigger is left alone —
     which forms feed it depends on the account, so run pp_forms.py afterwards.
  6. Status of every other model workflow mirrored (draft/published), except
     08 Paid Ads, which is left as it is (ads tracking is per client).

Snapshot master ("Snapshot Pool Profits", source of the V9 snapshot) is now the model itself: change it there, then
Pedro clicks Refresh on the snapshot. --template (blank the model's users) only matters with an old --model-dir.

Full sequence for an account: pp_dump → pp_mirror --apply → pp_dump →
pp_forms --apply → pp_fix --drop-booking --apply → pp_dump → pp_audit/pp_compare.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict
from urllib.parse import unquote

import requests
from _common import PRIORITY, ROOT, load_dotenv, location_dirs
from pp_audit import load
from pp_source_tags import drop_step

from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency, GHLError

BACKUP = ROOT / "backup"

CONTENT = [
    "Answered Incoming Call To Pipeline",
    "Missed Incoming Call To Pipeline",
    "Missed New Lead - Initial SMS Follow-up",
    "SMS Customer Reply to pipeline",
    "No Response Follow-up",
    "No-Show Follow-up",
    "Quote Sent Follow-up",
    "Won Stage",
    "Review Request",
    "Contact Created -> add owner",
]
STEPS_ONLY = ["Website Form Fill To Pipeline"]
ALIASES = {
    "Missed Incoming Call To Pipeline": ["Incoming Call To Pipeline"],
    "Missed New Lead - Initial SMS Follow-up": ["New Lead - Initial SMS Follow-up"],
    "SMS Customer Reply to pipeline": ["SMS Customer Reply"],
}
# target stage names that are the same stage as the model's (older/custom pipelines)
STAGE_ALIASES = {
    "🆕 New Lead": ["🚨 New Lead", "New Lead"],
    "💬 In Communication": ["In Communications", "In Communication"],
    "📅 Scheduled": ["Booked Inspection", "Scheduled"],
    "🏆 Won - Weekly Pool Service": ["🏆 Won", "🎉 Won Customer", "Won Customer"],
    "🔄 Recurring Customer": ["Current Customer", "Recurring Customer"],
    "❌ Lost": ["Lost Customer", "Lost"],
    "🚫 Spam": ["SPAM", "Spam"],
}
# never published by the mirror — it rings the model account's users and greets
# callers with another business's voicemail (see docs/TODO.md)
FORCE_DRAFT = {"Sequential Call Routing"}
# draft in the master only because it has no Google place / users: the target keeps its own status (21/12)
MASTER_KEEP_STATUS = {"Review Request"}
SKIP_STATUS_FOLDERS = ("08 Paid Ads",)
TRIGGER_DROP = ("id", "_id", "date_added", "date_updated", "deleted", "origin_id",
                "company_id", "company_age", "last_conditions_change_at", "belongs_to")


def model_only(step: dict) -> bool:
    """Internal e-mails to a fixed address belong to the model's client (Southern → Brett): never copied."""
    at = step.get("attributes") or {}
    return step.get("type") == "internal_notification" and at.get("type") == "email" and \
        (at.get("email") or {}).get("userType") == "custom_email"


def drop_plain_step(tpl: list[dict], sid: str) -> list[dict]:
    """drop_step that also goes past a condition/wait: the following nodes of the same chain move up one, and so do
    the transitions hanging from a multi-path node (their order is the node's + 1); what is inside a branch keeps its
    own order (each branch starts at 0)."""
    by = {s["id"]: s for s in json.loads(json.dumps(tpl))}
    gone = by.pop(sid)
    nxt = gone.get("next")
    if isinstance(nxt, list):
        raise SystemExit("cannot drop a condition node")
    for s in by.values():
        if s.get("next") == sid:
            if nxt:
                s["next"] = nxt
            else:
                s.pop("next")
    cur = by.get(nxt) if nxt else None
    if cur:
        if gone.get("parentKey"):
            cur["parentKey"] = gone["parentKey"]
        else:
            cur.pop("parentKey", None)
    while cur:
        cur["order"] -= 1
        if isinstance(cur.get("next"), list):
            for t in by.values():
                if t.get("parent") == cur["id"] and t.get("parentKey") == cur["id"]:
                    t["order"] -= 1
            break
        cur = by.get(cur.get("next")) if isinstance(cur.get("next"), str) else None
    return list(by.values())


def review_place(side: Side) -> str | None:
    """Google place of an account whose profile has none (GBP not connected): from google_review_link."""
    link = next(((c.get("value") or "").strip() for c in side.custom_values
                 if "google_review_link" in (c.get("fieldKey") or "")), "")
    m = re.search(r"placeid=([\w-]+)", link)
    if m:
        return m.group(1)
    if not re.match(r"https?://(g\.page|goo\.gl|maps\.app\.goo\.gl)/", link):
        return None
    # g.page/r/…/review → …writereview?placeid=<place> behind Google's sign-in redirect
    # (a browser user agent gets a maps URL without the placeid instead)
    try:
        final = requests.get(link, headers={"User-Agent": "curl/8.5.0"}, timeout=20).url
    except requests.RequestException:
        return None
    m = re.search(r"placeid=([\w-]+)", unquote(final))
    return m.group(1) if m else None


def norm(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def wf_signature(wf: dict) -> tuple:
    """What a workflow does, ignoring ids and texts: its steps (type + name) and trigger types."""
    steps = sorted((s.get("type") or "", norm(s.get("name"))) for s in (wf.get("workflowData") or {}).get("templates") or [])
    trig = sorted(t.get("type") or "" for t in wf.get("triggers") or [] if not t.get("deleted"))
    return tuple(steps), tuple(trig)


_STOCK: dict | None = None


def stock_baseline(model: "Side") -> dict:
    """Workflow signatures and template texts the snapshot itself carries: anything found identical in 3+ dumped
    accounts (old snapshot copies) or in the model. A client's own change shows up as a one-off (--keep-status)."""
    global _STOCK
    if _STOCK is not None:
        return _STOCK
    cache = ROOT / "dump" / "_stock_baseline.json"  # frozen before a fleet run (parallel dumps would be read half-written)
    if cache.exists():
        raw = json.loads(cache.read_text())
        _STOCK = {"sigs": {k: {(tuple(map(tuple, a)), tuple(b)) for a, b in v} for k, v in raw["sigs"].items()},
                  "texts": {k: set(v) for k, v in raw["texts"].items()}}
        return _STOCK
    sigs, texts = defaultdict(Counter), defaultdict(Counter)
    for d in location_dirs():
        side = Side(d)
        for w in side.index:
            sigs[norm(w["name"])][wf_signature(side.wf(w["id"]))] += 1
        for sn in side.snippets:
            texts[norm(sn.get("name"))][json.dumps(sn.get("template"), sort_keys=True)] += 1
    _STOCK = {"sigs": {k: {sg for sg, n in c.items() if n >= 3} for k, c in sigs.items()},
              "texts": {k: {t for t, n in c.items() if n >= 3} for k, c in texts.items()}}
    for w in model.index:
        _STOCK["sigs"].setdefault(norm(w["name"]), set()).add(wf_signature(model.wf(w["id"])))
    for sn in model.snippets:
        _STOCK["texts"].setdefault(norm(sn.get("name")), set()).add(json.dumps(sn.get("template"), sort_keys=True))
    return _STOCK


class Side:
    """One sub-account as dumped."""

    def __init__(self, d):
        self.dir = d
        self.location = load(d / "location.json", {})
        self.loc = self.location["id"]
        self.name = self.location.get("name")
        self.index = load(d / "workflows" / "_index.json", [])
        self.snippets = load(d / "snippets.json", [])
        self.forms = load(d / "forms.json", [])
        self.pipelines = load(d / "pipelines.json", [])
        self.users = load(d / "users.json", [])
        self.custom_values = load(d / "custom_values.json", [])
        self.calendars = load(d / "calendars.json", [])
        self.custom_fields = load(d / "custom_fields.json", [])

    def wf(self, wid: str) -> dict:
        return load(self.dir / "workflows" / f"{wid}.json", {})

    def pool_pipeline(self) -> dict:
        for p in self.pipelines:
            if "pool leads" in norm(p.get("name")):
                return p
        return self.pipelines[0] if self.pipelines else {}


class Mirror:
    def __init__(self, agency: Agency | None, model: Side, target: Side, apply: bool, publish: bool,
                 full: bool = False, template: bool = False, keep_status: bool = False, new_only: bool = False,
                 only_wf: list[str] | None = None):
        self.only_wf = only_wf or []  # --only-wf: limit steps 3-5 to these model workflows (Sparkling 7/12)
        self.agency, self.m, self.t = agency, model, target
        self.apply, self.publish, self.full, self.template = apply, publish, full, template
        self.keep_status = keep_status or new_only
        self.new_only = new_only  # another agency's account (Pool Duck): only create what is missing, never update
        self.specific: list[str] = []  # --keep-status: the account's own version of a snapshot workflow, left alone
        self.folders: dict[str, str] = {}
        self.ids: dict[str, str] = {model.loc: target.loc}
        self.log: list[str] = []
        self.problems: list[str] = []
        self.no_place: str | None = None  # model's Google place when the target has none
        self.created: dict[str, str] = {}  # target workflow created here → model workflow id
        self.stamp = time.strftime("%Y%m%d-%H%M%S")
        self.bdir = BACKUP / target.dir.name
        # canonical target workflow per name (oldest copy wins)
        groups = defaultdict(list)
        for w in target.index:
            groups[norm(w["name"])].append(w)
        self.dupes = []
        self.t_by_name = {}
        for key, ws in groups.items():
            ws.sort(key=lambda w: target.wf(w["id"]).get("createdAt", ""))
            self.t_by_name[key] = ws[0]
            self.dupes += ws[1:]

    # ── helpers ────────────────────────────────────────────────────────────

    def say(self, msg: str) -> None:
        self.log.append(msg)
        print(msg)

    def backup(self, kind: str, obj_id: str, data) -> None:
        self.bdir.mkdir(parents=True, exist_ok=True)
        (self.bdir / f"{kind}-{obj_id}-{self.stamp}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=1))

    def target_wf(self, model_name: str) -> dict | None:
        for name in [model_name, *ALIASES.get(model_name, [])]:
            if norm(name) in self.t_by_name:
                return self.t_by_name[norm(name)]
        return None

    def put_workflow(self, wid: str, name: str, status: str, steps: list | None = None) -> dict:
        live = self.agency.workflow(self.t.loc, wid)
        self.backup("workflow", wid, live)
        body = {"name": name, "version": live.get("version", 1), "status": status,
                "parentId": getattr(self, "move_to", None) or live.get("parentId"),
                "workflowData": {"templates": steps if steps is not None
                                 else (live.get("workflowData") or {}).get("templates") or []}}
        if wid in self.created:  # a POSTed workflow starts with re-entry off: take the model's
            model = self.m.wf(self.created[wid])
            body.update({k: model[k] for k in ("allowMultiple", "allowMultipleOpportunity") if k in model})
        self.agency.call("PUT", BACKEND, f"/workflow/{self.t.loc}/{wid}", body=body)
        after = self.agency.workflow(self.t.loc, wid)
        if after.get("status") != status or after.get("name") != name:
            self.problems.append(f"{name}: depois do PUT ficou status={after.get('status')} nome={after.get('name')}")
        return after

    # ── 1. duplicates ──────────────────────────────────────────────────────

    def dedupe(self) -> None:
        live_dupes = [w for w in self.dupes if w["status"] == "published"]
        if not live_dupes:
            return
        self.say(f"\n[1] {len(live_dupes)} workflows duplicados publicados → draft (mantida a cópia mais antiga)")
        for w in live_dupes:
            self.say(f"    draft: {w['name']} ({w['id'][:8]}, cópia de {self.t.wf(w['id']).get('createdAt', '')[:10]})")
            if self.apply:
                self.put_workflow(w["id"], w["name"], "draft")

    # ── 2. pipeline ────────────────────────────────────────────────────────

    def pipeline(self) -> None:
        mp, tp = self.m.pool_pipeline(), self.t.pool_pipeline()
        if self.new_only and "pool leads" not in norm(tp.get("name")):
            self.problems.append("--new-only: a conta não tem a pipeline 'Pool Leads' (criar antes; a dela não é tocada)")
            tp = {}
        if not tp:
            self.problems.append("alvo sem pipeline Pool Leads")
            return
        self.ids[mp["id"]] = tp["id"]
        t_by = {norm(s["name"]): s for s in tp["stages"]}
        keep = ("id", "name", "showInFunnel", "showInPieChart", "color")
        new, used = [], set()
        for ms in mp["stages"]:
            found = None
            for name in [ms["name"], *STAGE_ALIASES.get(ms["name"], [])]:
                if norm(name) in t_by and t_by[norm(name)]["id"] not in used:
                    found = t_by[norm(name)]
                    break
            if found:
                used.add(found["id"])
                stage = {k: found[k] for k in keep if k in found}
                stage["name"] = ms["name"]
            else:
                stage = {k: ms[k] for k in keep if k in ms and k != "id"}
            new.append(stage)
        # stages only the target has stay, right after Recurring Customer — except in
        # --full, where an empty one is dropped so the funnel is exactly the model's
        extras = [{k: s[k] for k in keep if k in s} for s in tp["stages"] if s["id"] not in used]
        if self.full and extras:
            busy = self.stage_counts(tp["id"])
            dropped = [e["name"] for e in extras if not busy.get(e["id"])]
            extras = [e for e in extras if busy.get(e["id"])]
            if dropped:
                self.say(f"    etapas só do alvo, vazias → removidas: {dropped}")
        if extras:
            at = next((i + 1 for i, s in enumerate(new) if "recurring" in norm(s["name"])), len(new))
            new[at:at] = extras
        for i, s in enumerate(new):
            s["position"] = i
        before = [s["name"] for s in tp["stages"]]
        after = [s["name"] for s in new]
        new_name = mp["name"] if self.full else tp["name"]
        if before != after or new_name != tp["name"]:
            self.say("\n[2] Pipeline Pool Leads\n    antes:  " + " | ".join(before) + "\n    depois: " + " | ".join(after))
            if self.apply:
                live = next(p for p in self.agency.pipelines(self.t.loc) if p["id"] == tp["id"])
                self.backup("pipeline", tp["id"], live)
                self.agency.call("PUT", SERVICES, f"/opportunities/pipelines/{tp['id']}",
                                 body={"name": new_name, "stages": new})
                for _ in range(10):  # GHL reads lag a few seconds behind the write
                    tp = next(p for p in self.agency.pipelines(self.t.loc) if p["id"] == tp["id"])
                    if [s["name"] for s in tp["stages"]] == after:
                        break
                    time.sleep(3)
                self.t.pipelines = [tp if p["id"] == tp["id"] else p for p in self.t.pipelines]
        t_names = {norm(s["name"]): s["id"] for s in tp["stages"]}
        for ms in mp["stages"]:
            if norm(ms["name"]) in t_names:
                self.ids[ms["id"]] = t_names[norm(ms["name"])]
            elif not self.apply:
                self.ids[ms["id"]] = f"<nova etapa {ms['name']}>"
            else:
                self.problems.append(f"etapa '{ms['name']}' não apareceu no alvo")

    def stage_counts(self, pipeline_id: str) -> Counter:
        counts, page = Counter(), 1
        while True:
            r = self.agency.get(SERVICES, "/opportunities/search", {
                "location_id": self.t.loc, "pipeline_id": pipeline_id, "limit": 100, "page": page})
            rows = r.get("opportunities", [])
            counts.update(o["pipelineStageId"] for o in rows)
            if len(rows) < 100:
                return counts
            page += 1

    # ── --full: folders and custom fields the model's workflows need ──────────

    def folder_for(self, mw: dict) -> str | None:
        name = mw.get("folder") or ""
        if not name:
            return None
        if name in self.folders:
            return self.folders[name]
        for w in self.t.index:
            if w.get("folder") == name:
                self.folders[name] = self.t.wf(w["id"]).get("parentId")
                return self.folders[name]
        self.say(f"    cria pasta '{name}'")
        if self.apply:
            res = self.agency.call("POST", BACKEND, f"/workflow/{self.t.loc}", body={"name": name, "type": "directory"})
            self.folders[name] = res.get("id") or res.get("_id")
        else:
            self.folders[name] = f"<pasta {name}>"
        return self.folders[name]

    def custom_fields(self, names: list[str]) -> None:
        raw = "".join(json.dumps(self.m.wf(w["id"])) for w in self.m.index if w["name"] in names)
        have = {norm(c.get("fieldKey") or c["name"]) for c in self.t.custom_fields}
        for c in self.m.custom_fields:
            if c["id"] not in raw or norm(c.get("fieldKey") or c["name"]) in have:
                continue
            self.say(f"    cria campo '{c['name']}' ({c['dataType']})")
            if not self.apply:
                self.ids[c["id"]] = f"<campo {c['name']}>"
                continue
            body = {"name": c["name"], "dataType": c["dataType"], "placeholder": c.get("placeholder", ""),
                    "position": c.get("position", 0), "model": c.get("model", "contact")}
            if c.get("picklistOptions"):
                body["options"] = c["picklistOptions"]
            res = self.agency.call("POST", SERVICES, f"/locations/{self.t.loc}/customFields", body=body)
            made = res.get("customField") or res
            if made.get("fieldKey") != c.get("fieldKey"):
                self.problems.append(f"campo '{c['name']}' criado com fieldKey {made.get('fieldKey')} (modelo {c.get('fieldKey')})")
            self.ids[c["id"]] = made.get("id")
            self.t.custom_fields.append(made)

    # ── id maps ────────────────────────────────────────────────────────────

    def map_assets(self) -> None:
        t_forms = defaultdict(list)
        for f in self.t.forms:
            t_forms[norm(f["name"])].append(f.get("_id") or f.get("id"))
        for f in self.m.forms:
            cands = t_forms.get(norm(f["name"]))
            if cands:
                self.ids[f.get("_id") or f.get("id")] = cands[0]
        t_cal = {norm(c["name"]): c["id"] for c in self.t.calendars}
        for c in self.m.calendars:
            if norm(c["name"]) in t_cal:
                self.ids[c["id"]] = t_cal[norm(c["name"])]
        t_cf = {norm(c.get("fieldKey") or c["name"]): c["id"] for c in self.t.custom_fields}
        for c in self.m.custom_fields:
            key = norm(c.get("fieldKey") or c["name"])
            if key in t_cf:
                self.ids[c["id"]] = t_cf[key]
        # users: the target's main user (most referenced in its workflows, else first admin)
        t_user_ids = [u["id"] for u in self.t.users]
        counts = Counter()
        for w in self.t.index:
            raw = (self.t.dir / "workflows" / f"{w['id']}.json").read_text()
            for uid in t_user_ids:
                counts[uid] += raw.count(uid)
        main = counts.most_common(1)[0][0] if counts and counts.most_common(1)[0][1] else (t_user_ids or [""])[0]
        if len(t_user_ids) > 1:
            names = {u["id"]: u.get("name") for u in self.t.users}
            self.say(f"    usuário principal escolhido: {names.get(main)} (de {len(t_user_ids)} usuários)")
        for u in self.m.users:
            self.ids[u["id"]] = main
        self.main_user = main
        # the Review Request carries a hardcoded Google review link (placeid=…): it must
        # point at the target's own Google place, never the model's
        m_place = self.m.location.get("googlePlacesId")
        t_place = self.t.location.get("googlePlacesId") or (review_place(self.t) if m_place else None)
        if m_place and t_place:
            self.ids[m_place] = t_place
            if not self.t.location.get("googlePlacesId"):
                self.say(f"    link de review: place {t_place} (do google_review_link; Google não conectado na conta)")
        elif m_place:
            self.no_place = m_place
            self.problems.append("sem Google Place (perfil nem google_review_link): Review Request fica em draft, "
                                 "sem link de review — falta o link do cliente")

    def map_workflows(self) -> None:
        for w in self.m.index:
            tw = self.target_wf(w["name"])
            if tw:
                self.ids[w["id"]] = tw["id"]

    def remap(self, obj):
        raw = json.dumps(obj, ensure_ascii=False)
        for src in sorted(self.ids, key=len, reverse=True):
            if src and self.ids[src]:
                raw = raw.replace(src, self.ids[src])
        return json.loads(raw)

    def fill_users(self, steps: list[dict], name: str) -> list[dict]:
        """Model = the master (no users): an empty "Assign to user" / notify-user step gets the target's main user
        (with Southern as the model, Brett's id was remapped to it)."""
        for st in steps:
            at = st.get("attributes") or {}
            if st.get("type") == "assign_user" and not at.get("user_list"):
                at["user_list"] = [self.main_user]
                # without the round-robin weights the step assigns nobody (Miracle 29/12, tested)
                at.update({"traffic_weightage": {self.main_user: 1},
                           "traffic_index": [{"id": self.main_user, "indexes": [1]}], "total_index": 1})
                at.pop("customUserList", None)
                self.say(f"      '{st.get('name')}': usuário principal da conta (o master não tem usuário)")
            sub = at.get(at.get("type")) if isinstance(at.get(at.get("type")), dict) else None
            if st.get("type") == "internal_notification" and sub and sub.get("userType") == "user" \
                    and not sub.get("selectedUser"):
                sub["selectedUser"] = self.main_user
                self.say(f"      '{st.get('name')}': aviso para o usuário principal (o master não tem usuário)")
        return steps

    def blank_users(self, obj):
        """Snapshot master (--template): the model's users have no counterpart there; their ids become empty
        (a loaded snapshot blanks unknown users anyway, and onboarding sets the client's representative)."""
        users = {u["id"] for u in self.m.users} - {u["id"] for u in self.t.users}
        if isinstance(obj, dict):  # also {"<user>": weight} and [{"id": "<user>", …}] (assign_user)
            return {k: self.blank_users(v) for k, v in obj.items() if k not in users}
        if isinstance(obj, list):
            return [self.blank_users(v) for v in obj
                    if not (isinstance(v, str) and v in users) and not (isinstance(v, dict) and v.get("id") in users)]
        return "" if isinstance(obj, str) and obj in users else obj

    def leftovers(self, obj) -> list[str]:
        raw = json.dumps(obj, ensure_ascii=False)
        model_ids = {self.m.loc, *(u["id"] for u in self.m.users),
                     *(s["_id"] for s in self.m.snippets),
                     *((f.get("_id") or f.get("id")) for f in self.m.forms),
                     *(c["id"] for c in self.m.calendars), *(c["id"] for c in self.m.custom_fields),
                     *(w["id"] for w in self.m.index)}
        for p in self.m.pipelines:
            model_ids.add(p["id"])
            model_ids |= {s["id"] for s in p["stages"]}
        return sorted(i for i in model_ids if i and i in raw and self.ids.get(i) != i)

    def split_from_live(self) -> bool:
        inc = self.target_wf("Missed Incoming Call To Pipeline")
        return bool(inc and inc.get("status") == "published" and not inc["id"].startswith("<")
                    and inc["id"] not in self.created and not self.own_version("Missed Incoming Call To Pipeline", inc))

    def our_copy(self, name: str, tw: dict) -> bool:
        """Empty, or only steps the model has: a copy an earlier (interrupted) run made — safe to fill."""
        mw = next((w for w in self.m.index if w["name"] == name), None)
        if not mw:
            return False
        model_steps = {(s.get("type"), norm(s.get("name"))) for s in
                       (self.m.wf(mw["id"]).get("workflowData") or {}).get("templates") or []}
        live = self.t.wf(tw["id"])
        have = {(s.get("type"), norm(s.get("name"))) for s in (live.get("workflowData") or {}).get("templates") or []}
        return have <= model_steps and tw.get("status") == "draft"

    def own_version(self, name: str, tw: dict) -> str | None:
        """--keep-status: why the account's copy of a snapshot workflow is its own (then it is left alone)."""
        if tw["id"].startswith("<") or tw["id"] in self.created:
            return None
        live = self.t.wf(tw["id"])
        if any(t.get("type") == "ivr_incoming_call" for t in live.get("triggers") or [] if not t.get("deleted")):
            return "IVR da conta (roteamento de ligação)"
        steps = (live.get("workflowData") or {}).get("templates") or []
        if any(s.get("type", "").startswith("ivr_") for s in steps) and (tw.get("status") != "draft" or any(
                (s.get("attributes") or {}).get("users") or (s.get("attributes") or {}).get("customNumbers")
                for s in steps if s.get("type") == "ivr_connect_call")):
            # BluVantage 11/11: a live call routing overwritten = calls ring nobody. Never rewrite call steps in use.
            return "roteamento de ligação da conta (passos de IVR publicados ou com usuário/número)"
        stock = stock_baseline(self.m)["sigs"]
        keys = [norm(name), *map(norm, ALIASES.get(name, [])), norm(tw["name"])]
        mw = next((w for w in self.m.index if w["name"] == name), None)
        model_steps = {(s.get("type"), norm(s.get("name"))) for s in
                       (self.m.wf(mw["id"]).get("workflowData") or {}).get("templates") or []} if mw else set()
        have = {(s.get("type"), norm(s.get("name"))) for s in (live.get("workflowData") or {}).get("templates") or []}
        if have <= model_steps:  # empty, or an earlier (partial) copy of the model: ours to update
            return None
        if not any(wf_signature(live) in stock.get(k, set()) for k in keys):
            mine = {(s.get("type"), s.get("name")) for s in (live.get("workflowData") or {}).get("templates") or []}
            return f"passos/gatilhos próprios ({len(mine)} passos, diferente do snapshot)"
        return None

    # ── 3. templates ───────────────────────────────────────────────────────

    def templates(self, names: list[str]) -> None:
        m_sn = {s["_id"]: s for s in self.m.snippets}
        t_sn = {norm(s["name"]): s for s in self.t.snippets}
        needed = {}
        for name in names:
            mw = next((w for w in self.m.index if w["name"] == name), None)
            if not mw:
                continue
            for step in (self.m.wf(mw["id"]).get("workflowData") or {}).get("templates") or []:
                ref = (step.get("attributes") or {}).get("template_id")
                if ref in m_sn:
                    needed[ref] = m_sn[ref]
        header = False
        for sid, ms in needed.items():
            ts = t_sn.get(norm(ms["name"]))
            if ts and ts.get("template") == ms.get("template"):
                self.ids[sid] = ts["_id"]
                continue
            if not header:
                self.say("\n[3] Templates")
                header = True
            text = (ms.get("template") or {}).get("body") or ""
            if re.search(r"southern|brett", json.dumps(ms.get("template")), re.I):
                self.problems.append(f"template '{ms['name']}' do modelo tem texto específico da Southern — pulado")
                continue
            if ts and self.new_only:
                self.ids[sid] = ts["_id"]
                self.say(f"    mantém o template da conta '{ms['name']}' (--new-only)")
                continue
            if ts and self.keep_status and json.dumps(ts.get("template"), sort_keys=True) not in \
                    stock_baseline(self.m)["texts"].get(norm(ts.get("name")), set()):
                self.ids[sid] = ts["_id"]
                self.say(f"    mantém o texto da conta em '{ms['name']}' (diferente do snapshot)")
                continue
            if ts:
                self.say(f"    atualiza '{ms['name']}': {re.sub(r'<[^>]+>', ' ', text)[:140]}")
                self.ids[sid] = ts["_id"]
                if self.apply:
                    self.backup("snippet", ts["_id"], ts)
                    self.agency.call("PUT", BACKEND, f"/snippets/{self.t.loc}/{ts['_id']}",
                                     body={"name": ts["name"], "type": ts["type"], "template": ms["template"]})
            else:
                self.say(f"    cria '{ms['name']}'")
                if self.apply:
                    res = self.agency.call("POST", BACKEND, f"/snippets/{self.t.loc}",
                                           body={"name": ms["name"], "type": ms["type"], "template": ms["template"]})
                    self.ids[sid] = (res.get("snippet") or res).get("id") or (res.get("snippet") or res).get("_id")
                else:
                    self.ids[sid] = f"<novo template {ms['name']}>"

    # ── 4/5. workflows ─────────────────────────────────────────────────────

    def names(self) -> list[str]:
        if self.only_wf:
            return [n for n in self._names() if n in self.only_wf]
        return self._names()

    def _names(self) -> list[str]:
        if self.keep_status:  # every model workflow, except per-client ads tracking and the model's call routing
            extra = [w["name"] for w in self.m.index if w["name"] not in CONTENT + STEPS_ONLY
                     and not (w.get("folder") or "").startswith(SKIP_STATUS_FOLDERS) and w["name"] not in FORCE_DRAFT
                     and not w["name"].startswith("IVR") and not w["name"].endswith("Call - Tag")]  # per-client lines
            return CONTENT + STEPS_ONLY + extra
        return [w["name"] for w in self.m.index] if self.full else CONTENT + STEPS_ONLY

    def ensure_created(self) -> None:
        for name in self.names():
            if self.target_wf(name):
                continue
            mw = next((w for w in self.m.index if w["name"] == name), None)
            if not mw:
                continue
            if self.full or (self.keep_status and name not in CONTENT + STEPS_ONLY):
                parent, where = self.folder_for(mw), mw.get("folder", "—")
            else:
                sibling = next((w for w in self.t.index if w.get("folder") == mw.get("folder")), None) \
                    or self.target_wf("Missed Incoming Call To Pipeline") or {}
                parent = self.t.wf(sibling["id"]).get("parentId") if sibling else None
                where = sibling.get("folder", "—")
            self.say(f"\n[4] cria workflow '{name}' (pasta {where})")
            if self.apply and any(w.get("name") == name for w in self.agency.workflows(self.t.loc)):
                # Capital 12/11: the dump missed "No Response Follow-up" (listing lag) and a 2nd published copy was made
                self.say("      já existe ao vivo (o dump estava defasado) — não crio; rodar pp_dump de novo")
                self.problems.append(f"{name}: existe ao vivo mas não no dump — refazer o dump")
                continue
            if self.apply:
                res = self.agency.call("POST", BACKEND, f"/workflow/{self.t.loc}",
                                       body={"name": name, "parentId": parent, "status": "draft"})
                wid = res.get("id") or res.get("_id")
                created = {"id": wid, "name": name, "status": "draft"}
                self.created[wid] = mw["id"]
            else:
                created = {"id": f"<novo {name}>", "name": name, "status": "draft"}
            self.t_by_name[norm(name)] = created
            self.ids[mw["id"]] = created["id"]

    def triggers(self, mw: dict, tw: dict, model_wf: dict, first_step: str | None) -> None:
        m_tr = [t for t in model_wf.get("triggers") or [] if not t.get("deleted")]
        t_tr = [] if not self.apply or tw["id"].startswith("<") else \
            [t for t in self.agency.triggers(self.t.loc, tw["id"]) if not t.get("deleted")]
        if not self.apply:
            t_tr = [t for t in self.t.wf(tw["id"]).get("triggers") or [] if not t.get("deleted")] \
                if not tw["id"].startswith("<") else []
        for i, mt in enumerate(m_tr):
            body = self.remap({k: v for k, v in mt.items() if k not in TRIGGER_DROP})
            body.update({"workflowId": tw["id"], "workflow_id": tw["id"], "location_id": self.t.loc,
                         "actions": [{"workflow_id": tw["id"], "type": "add_to_workflow"}]})
            if first_step and not body.get("targetActionId"):
                body["targetActionId"] = first_step
            left = self.leftovers(body)
            if left:
                self.problems.append(f"{mw['name']}: gatilho com ids do modelo sem par no alvo {left}")
                continue
            if not self.apply:
                continue
            if i < len(t_tr):
                self.backup("trigger", t_tr[i]["id"], t_tr[i])
                self.agency.call("PUT", BACKEND, f"/workflow/{self.t.loc}/trigger/{t_tr[i]['id']}",
                                 body={**body, "id": t_tr[i]["id"]})
                self.ids[mt["id"]] = t_tr[i]["id"]
            else:
                res = self.agency.call("POST", BACKEND, f"/workflow/{self.t.loc}/trigger", body=body)
                if res.get("id"):
                    self.agency.call("PUT", BACKEND, f"/workflow/{self.t.loc}/trigger/{res['id']}",
                                     body={**body, "id": res["id"]})
                    self.ids[mt["id"]] = res["id"]
        for extra in t_tr[len(m_tr):]:
            if self.apply:
                self.backup("trigger", extra["id"], extra)
                self.agency.call("DELETE", BACKEND, f"/workflow/{self.t.loc}/trigger/{extra['id']}")
        self.say(f"      gatilhos: {len(m_tr)} do modelo" +
                 (f", {len(t_tr) - len(m_tr)} sobrando no alvo → removidos (backup salvo)" if len(t_tr) > len(m_tr) else ""))

    def trigger_tags(self) -> None:
        have = {norm(t.get("name")) for t in load(self.t.dir / "tags.json", [])}
        want = set()
        for name in self.names():
            mw = next((w for w in self.m.index if w["name"] == name), None)
            for tr in (self.m.wf(mw["id"]).get("triggers") or []) if mw else []:
                for c in tr.get("conditions") or []:
                    if str(c.get("field", "")).lower().startswith("tag"):
                        vals = c["value"] if isinstance(c.get("value"), list) else [c.get("value")]
                        want |= {v for v in vals if isinstance(v, str) and v}
        missing = sorted(t for t in want if norm(t) not in have)
        if missing:
            self.say(f"\n    cria tags usadas em gatilhos: {missing}")
            if self.apply:
                for tag in missing:
                    self.agency.call("POST", BACKEND, f"/workflow/{self.t.loc}/tags/create", body={"tag": tag})

    def content(self) -> None:
        self.trigger_tags()
        self.say("\n[4] Workflows copiados do modelo (passos + gatilhos)")
        for name in self.names():
            mw = next((w for w in self.m.index if w["name"] == name), None)
            tw = self.target_wf(name)
            if not mw or not tw:
                self.problems.append(f"{name}: sem par (modelo={bool(mw)}, alvo={bool(tw)})")
                continue
            if self.new_only and not (tw["id"] in self.created or tw["id"].startswith("<") or self.our_copy(name, tw)):
                self.specific.append(f"{tw['name']} [{tw.get('status')}]: já existe na conta — não mexi (--new-only)")
                self.say(f"    {tw['name']}: já existe — não mexi")
                continue
            if self.keep_status:
                why = self.own_version(name, tw)
                if why:
                    self.specific.append(f"{tw['name']} [{tw.get('status')}]: {why}")
                    self.say(f"    {tw['name']}: NÃO mexi — {why}")
                    continue
            model_wf = self.m.wf(mw["id"])
            steps = self.remap((model_wf.get("workflowData") or {}).get("templates") or [])
            for s in [s for s in steps if model_only(s)]:  # e.g. Southern's lead e-mail to Brett
                steps = drop_step(steps, s["id"])
                self.say(f"      sem o passo '{s['name']}' (e-mail para {s['attributes']['email'].get('to')}, só do modelo)")
            # "Remove from Workflow" naming a model workflow the target doesn't have (old-snapshot accounts without
            # Appointment Confirmation/Reminders, 10/11): nothing to remove the contact from → drop that id / the step
            m_wf = {w["id"]: w["name"] for w in self.m.index}
            for s in [s for s in steps if s.get("type") == "remove_from_workflow"]:
                ids = (s.get("attributes") or {}).get("workflow_id") or []
                gone = [i for i in ids if i in m_wf and i not in self.ids]
                if not gone:
                    continue
                keep = [i for i in ids if i not in gone]
                what = ", ".join(m_wf[i] for i in gone)
                if keep:
                    s["attributes"]["workflow_id"] = keep
                    self.say(f"      '{s['name']}': sem {what} (a conta não tem)")
                else:
                    if isinstance(s.get("next"), str):
                        self.ids[s["id"]] = s["next"]  # a trigger aimed at the dropped step starts at the next one
                    steps = drop_plain_step(steps, s["id"])
                    self.say(f"      sem o passo '{s['name']}' (tirava de {what}, que a conta não tem)")
            if self.template:
                steps = self.blank_users(steps)
                def userless(st: dict) -> bool:  # GHL refuses these without a user
                    at = st.get("attributes") or {}
                    if st.get("type") == "assign_user":
                        return not at.get("user_list")
                    sub = at.get(at.get("type")) if isinstance(at.get(at.get("type")), dict) else {}
                    return st.get("type") == "internal_notification" and sub.get("userType") == "user" \
                        and not sub.get("selectedUser")
                if any(userless(st) for st in steps):
                    self.problems.append(f"{name}: aviso/atribuição sem usuário no master — mantido como está")
                    continue
            if not self.m.users and not self.template and self.main_user:
                steps = self.fill_users(steps, name)
            left = self.leftovers(steps)
            if left:
                self.problems.append(f"{name}: passos com ids do modelo sem par no alvo {left} — não copiado")
                continue
            status = mw["status"] if (self.publish or mw["status"] == "draft") else tw.get("status", "draft")
            if not self.m.users and name in MASTER_KEEP_STATUS:
                status = "draft" if tw["id"] in self.created or tw["id"].startswith("<") else tw.get("status", "draft")
            if self.keep_status:  # Pedro 11/11: what is live stays live, drafts and new ones stay draft
                status = "draft" if tw["id"] in self.created or tw["id"].startswith("<") else tw.get("status", "draft")
                if name == "Answered Incoming Call To Pipeline" and status == "draft" and self.split_from_live():
                    # the old "Incoming Call" handled every call on the line; the model splits it in Missed + Answered,
                    # so the answered half goes live with it or answered callers stop getting a card
                    status = "published"
                    self.say("      (metade 'atendida' do Incoming Call publicado → publicado junto)")
            if self.keep_status and self.no_place and self.no_place in json.dumps(steps) \
                    and not (tw["id"] in self.created or tw["id"].startswith("<")):
                self.specific.append(f"{tw['name']} [{tw.get('status')}]: sem Google place da conta — mantido o atual")
                self.say(f"    {tw['name']}: NÃO mexi — sem link do Google da conta (o atual fica)")
                continue
            if self.no_place and self.no_place in json.dumps(steps):  # never the model's Google page
                for st in steps:
                    if self.no_place in (st.get("attributes") or {}).get("overrideReviewLink", ""):
                        st["attributes"]["overrideReviewLink"] = ""
                status = "draft"
            if self.full and name in FORCE_DRAFT:
                status = "draft"
            if self.full and mw.get("folder"):
                self.move_to = self.folder_for(mw)
            rename = f" (renomeado de '{tw['name']}')" if tw["name"] != name else ""
            self.say(f"    {name}{rename}: {len(steps)} passos, status → {status}")
            if self.apply:
                self.put_workflow(tw["id"], name, status, steps)
            self.move_to = None
            if name in STEPS_ONLY:
                # Which forms feed this workflow depends on the account's own
                # forms and on who else listens to them: scripts/pp_forms.py.
                self.say("      gatilho de forms: mantido — rodar pp_forms.py depois")
            else:
                self.triggers(mw, tw, model_wf, steps[0]["id"] if steps else None)
                # if/else "which trigger fired?" names the MODEL's trigger ids: point them at the target's
                # (without this Won Stage / Review Request never branch: pp_trigger_ref_fix.py, 23/10)
                fixed = self.remap(steps)
                if self.apply and fixed != steps:
                    self.put_workflow(tw["id"], name, status, fixed)
                    self.say("      if/else por gatilho → gatilhos da conta")

    # ── 6. status ──────────────────────────────────────────────────────────

    def statuses(self) -> None:
        header = False
        for mw in self.m.index:
            if mw["name"] in self.names():  # already set by content()
                continue
            tw = self.target_wf(mw["name"])
            if not tw:
                continue
            if mw.get("folder", "").startswith(SKIP_STATUS_FOLDERS):
                continue
            want = mw["status"]
            if want == "published" and (not self.publish or mw["name"] in FORCE_DRAFT):
                continue
            if tw["status"] == want:
                continue
            if not header:
                self.say("\n[6] Status")
                header = True
            self.say(f"    {mw['name']}: {tw['status']} → {want}")
            if self.apply:
                try:
                    self.put_workflow(tw["id"], tw["name"], want)
                except GHLError as exc:
                    self.problems.append(f"{mw['name']}: GHL recusou mudar para {want} — {exc.body[:160]}")

    def draft_target_only(self) -> None:
        model_keys = {norm(n) for w in self.m.index for n in [w["name"], *ALIASES.get(w["name"], [])]}
        per_line = lambda n: n.startswith("IVR") or n.endswith("Call - Tag") or n in ("Google Ads SMS - New Lead",  # noqa: E731
                                                                                    "Won -> Google Ads")
        live_only = [w for w in self.t.index if w["status"] == "published" and norm(w["name"]) not in model_keys
                     and not per_line(w["name"])
                     and w["id"] not in {x["id"] for x in self.t_by_name.values() if norm(x["name"]) in model_keys}]
        if not live_only:
            return
        self.say("\n[7] Publicados que só existem no alvo → draft (o modelo não tem)")
        for w in live_only:
            self.say(f"    {w['name']}")
            if self.apply:
                self.put_workflow(w["id"], w["name"], "draft")

    def run(self) -> None:
        print(f"\n===== {self.t.name}  ←  modelo {self.m.name}  ({'APLICANDO' if self.apply else 'plano'})"
              + ("  [--keep-status]" if self.keep_status else ""))
        if self.keep_status:
            if [w for w in self.dupes if w["status"] == "published"]:
                self.say("    duplicados publicados (não mexi): " + ", ".join(
                    sorted({w["name"] for w in self.dupes if w["status"] == "published"})))
        else:
            self.dedupe()
        self.pipeline()
        self.map_assets()
        if self.full or self.keep_status:
            self.custom_fields(self.names())
        self.ensure_created()
        self.map_workflows()
        self.templates(self.names())
        self.content()
        if not self.keep_status:
            self.statuses()
        if self.full:
            self.draft_target_only()
        untouched = [w["name"] for w in self.t.index if not any(
            norm(w["name"]) in (norm(n), *map(norm, ALIASES.get(n, []))) for n in [x["name"] for x in self.m.index])]
        if untouched:
            self.say("\n    só no alvo (não mexi): " + ", ".join(sorted(set(untouched))))
        for p in self.problems:
            print(f"  ⚠ {p}")
        for p in self.specific:
            print(f"  ◆ específico da conta: {p}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", action="append", required=True)
    parser.add_argument("--model", default=PRIORITY["model"])
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--no-publish", action="store_true",
                        help="never publish anything (only content, and drafts where the model is draft)")
    parser.add_argument("--full", action="store_true",
                        help="account NOT built from the snapshot: create every model workflow, folder "
                             "and custom field, make the funnel exactly the model's, draft target-only workflows")
    parser.add_argument("--template", action="store_true",
                        help="target is the snapshot master (only with an old --model-dir: the master is the model now)")
    parser.add_argument("--keep-status", action="store_true",
                        help="old accounts (Pedro 11/11): update the snapshot workflows in place keeping draft/published, "
                             "create the missing ones as draft, leave the account's own versions and texts alone, no dedupe")
    parser.add_argument("--model-dir", help="model dump folder (absolute or relative to the repo), e.g. for another agency")
    parser.add_argument("--new-only", action="store_true",
                        help="another agency's account: create only what is missing (as draft); never update its workflows/templates")
    parser.add_argument("--freeze-stock", action="store_true", help="write dump/_stock_baseline.json and exit")
    parser.add_argument("--client-wording-ok", action="store_true",
                        help="mirror even an account whose messages carry the client's own wording (config/*_wording.json)")
    parser.add_argument("--only-wf", action="append",
                        help="only this model workflow (repeatable), e.g. --keep-status --only-wf 'Review Request'")
    args = parser.parse_args()
    load_dotenv()
    model = Side((ROOT / args.model_dir) if args.model_dir else location_dirs([args.model])[0])
    if args.freeze_stock:
        st = stock_baseline(model)
        (ROOT / "dump" / "_stock_baseline.json").write_text(json.dumps(
            {"sigs": {k: [[list(map(list, a)), list(b)] for a, b in v] for k, v in st["sigs"].items()},
             "texts": {k: sorted(v) for k, v in st["texts"].items()}}))
        print("stock baseline frozen")
        return 0
    agency = Agency() if (args.apply or args.full) else None
    wording = {json.loads(f.read_text())["location"]: f.name for f in (ROOT / "config").glob("*_wording.json")}
    for d in location_dirs(args.target):
        if d == model.dir:
            continue
        side = Side(d)
        if args.apply and side.loc in wording and not args.client_wording_ok:
            print(f"== {d.name}: SMS/e-mails com texto do próprio cliente (config/{wording[side.loc]}) — o espelho "
                  f"voltaria o texto da {model.dir.name}. Pulado; --client-wording-ok e depois pp_wording.py --apply.")
            continue
        if args.keep_status and not args.new_only and "pool leads" not in " ".join(norm(p.get("name")) for p in side.pipelines):
            print(f"== {d.name}: sem pipeline 'Pool Leads' — estrutura própria, não mexi")
            continue
        Mirror(agency, model, side, args.apply, not args.no_publish, args.full, args.template,
               args.keep_status, args.new_only, args.only_wf).run()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except GHLError as exc:
        print(f"\nERRO GHL: {exc}", file=sys.stderr)
        raise SystemExit(2)
