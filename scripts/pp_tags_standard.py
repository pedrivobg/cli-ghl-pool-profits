#!/usr/bin/env python3
"""Ed 14/12: cria o conjunto padrão de tags (só cria; não renomeia nada). Backup da lista em backup/tags.
    python3 scripts/pp_tags_standard.py <locationId> [--apply]   (rodar de dentro de scripts/)"""

import json, os, sys, time
from _common import load_dotenv; load_dotenv()
from cli_anything.gohighlevel.utils.agency import BACKEND, SERVICES, Agency
STD = ["new lead","current weekly service","one time repair","one time install","previous client leads","pool has heater","pool has salt cell","website form fill","inbound call","sms campaign","email campaign","gbp/website call in","appointment booked","google ads","facebook ads","yelp ads","mailer ads","flyer ads","lsa ads","spam likely","referral","missed call","review requested","no-show","follow-up","reactivation","reactivation campaign","won customer weekly","won customer one time","won customer construction","quote sent","in communication","do not remarket","dnd","lost lead","not qualified","drip campaign"]
a = Agency()
loc, apply = sys.argv[1], "--apply" in sys.argv
tags = a.tags(loc)
os.makedirs(f"../backup/tags", exist_ok=True)
json.dump(tags, open(f"../backup/tags/{loc}-{int(time.time())}.json","w"))
have = {(t.get("name") or "").strip().lower() for t in tags}
miss = [t for t in STD if t not in have]
print(loc, "faltam", len(miss), miss)
if apply:
    for t in miss:
        try: a.call("POST", BACKEND, f"/workflow/{loc}/tags/create", body={"tag": t})
        except Exception as e: print("ERR", t, str(e)[:120])
    time.sleep(5)
    have = {(t.get("name") or "").strip().lower() for t in a.tags(loc)}
    print("depois faltam", [t for t in STD if t not in have])
