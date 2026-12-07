#!/usr/bin/env python3
"""Fleet scan (Frank 7/12, after Sparkling's Brent AMYX "it kept hanging up"): published IVR workflows where a caller can
be dropped — a Connect call that rings ≤ 15 s, or one with nothing after it (no voicemail / no next ring), or a
"press 1" gather whose no-input branch just ends. Read only.

    python3 scripts/pp_ivr_dropscan.py            # Pool Profits agency (GHL_AGENCY=… for the others)
"""
from __future__ import annotations

from _common import load_dotenv

from cli_anything.gohighlevel.utils.agency import Agency


def scan(tpl: list[dict]) -> list[str]:
    by = {s["id"]: s for s in tpl}
    kids = {}
    for s in tpl:
        if s.get("parent"):
            kids.setdefault(s["parent"], []).append(s)
    out = []
    for s in tpl:
        at = s.get("attributes") or {}
        if s.get("type") == "ivr_connect_call":
            t = at.get("timeout")
            who = len(at.get("users") or []) + len(at.get("customNumbers") or [])
            nxt = s.get("next")
            if t is not None and int(t) <= 15:
                out.append(f"'{s.get('name')}' toca só {t} s ({who} destino)")
            if not nxt:
                out.append(f"'{s.get('name')}' sem passo depois (sem voicemail se não atender)")
        if s.get("type") == "ivr_gather":
            for k in kids.get(s["id"], []):
                if k.get("type") == "transition" and not k.get("next") and not kids.get(k["id"]):
                    out.append(f"'{s.get('name')}': ramo '{k.get('name') or 'sem nome'}' termina sem nada (desliga)")
    return out


def main() -> int:
    load_dotenv()
    a = Agency()
    n = 0
    for loc in a.locations():
        lid, name = loc.get("_id") or loc.get("id"), loc.get("name")
        try:
            wfs = [w for w in a.workflows(lid) if w.get("status") == "published"]
        except Exception as e:  # noqa: BLE001
            print(f"?? {name}: {e}"[:150]); continue
        for w in wfs:
            try:
                wf = a.workflow(lid, w["id"])
            except Exception:  # noqa: BLE001
                continue
            tpl = (wf.get("workflowData") or {}).get("templates") or []
            if not any(str(s.get("type", "")).startswith("ivr_") for s in tpl):
                continue
            for p in scan(tpl):
                n += 1
                print(f"{name} | {w.get('name')} ({w['id'][:8]}) | {p}")
    print(f"total: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
