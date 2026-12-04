#!/usr/bin/env python3
"""Pool Keepers: Skimmer customer export x CRM contacts (Nathan 2/12). Read-only.

    GHL_AGENCY=burchtech python3 scripts/pk_skimmer_crosscheck.py <Customers.xlsx> <out_dir>

Writes out_dir/renamed.csv (Skimmer customers tagged "Updated from GoHighLevel" = touched by the CRM->Skimmer sync, with
the CRM name(s) matched by e-mail/phone and a "looks like caller ID / not a real name" flag) and out_dir/shared.csv
(Skimmer customers matching 2+ CRM contacts = couples / 2 phones), plus a summary of CRM contacts that match a Skimmer
customer but are not tagged as existing customer.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import openpyxl

from _common import Agency, load_dotenv
from cli_anything.gohighlevel.utils.agency import SERVICES

CUST_TAGS = {"existing customer", "active client"}


def digits(p) -> str:
    d = re.sub(r"\D", "", str(p or ""))
    return d[-10:] if len(d) >= 10 else ""


def odd_name(n: str) -> bool:
    n = (n or "").strip()
    return (not n or len(n.split()) < 2 or n.isupper() or n.islower() or bool(re.search(r"\d", n))
            or "wireless" in n.lower() or "caller" in n.lower())


def main() -> int:
    xlsx, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    rows = list(openpyxl.load_workbook(xlsx, read_only=True).worksheets[0].iter_rows(values_only=True))
    hdr, data = rows[0], [dict(zip(rows[0], r)) for r in rows[1:]]
    load_dotenv()
    a = Agency()
    loc = [l for l in a.locations() if "pool keepers" in l["name"].lower()][0]["id"]
    contacts, after = [], None
    while True:
        params = {"locationId": loc, "limit": 100}
        if after:
            params.update(startAfterId=after[1], startAfter=after[0])
        r = a.call("GET", SERVICES, "/contacts/", params=params)
        page = r.get("contacts", [])
        contacts += page
        meta = r.get("meta") or {}
        if len(page) < 100 or not meta.get("startAfterId"):
            break
        after = (meta.get("startAfter"), meta.get("startAfterId"))
    by_email, by_phone = {}, {}
    for c in contacts:
        if c.get("email"):
            by_email.setdefault(c["email"].lower(), []).append(c)
        for p in [c.get("phone")] + [x.get("phone") for x in c.get("additionalPhones") or []]:
            if digits(p):
                by_phone.setdefault(digits(p), []).append(c)
    renamed, shared, untagged = [], [], []
    for s in data:
        emails = [str(s.get(f"Email{i}") or "").strip().lower() for i in range(1, 5)]
        phones = [digits(s.get(k)) for k in ("MobilePhone1", "MobilePhone2", "HomePhone", "WorkPhone")]
        match = {}
        for e in filter(None, emails):
            for c in by_email.get(e, []):
                match[c["id"]] = c
        for p in filter(None, phones):
            for c in by_phone.get(p, []):
                match[c["id"]] = c
        names = "; ".join(sorted({(c.get("contactName") or "").title() for c in match.values()}))
        tags = str(s.get("TagList") or "")
        if "Updated from GoHighLevel" in tags:
            renamed.append([s.get("FullNameOrCompanyDisplay") or s.get("FullName"), s.get("Status"), s.get("Email1"),
                            s.get("MobilePhone1"), names, "check" if odd_name(str(s.get("FullName") or "")) else ""])
        if len(match) > 1:
            shared.append([s.get("FullNameOrCompanyDisplay") or s.get("FullName"), s.get("Status"), names,
                           "; ".join((c.get("phone") or "") + " " + (c.get("email") or "") for c in match.values())])
        if str(s.get("Status") or "").lower() == "active":
            for c in match.values():
                if not CUST_TAGS & set(c.get("tags") or []):
                    untagged.append([s.get("FullName"), c["id"], c.get("contactName"), ",".join(c.get("tags") or [])])
    for name, hdr_, rows_ in (("renamed.csv", ["Skimmer name", "Status", "Email", "Mobile", "CRM contact name(s)", "Name looks odd"], renamed),
                              ("shared.csv", ["Skimmer customer", "Status", "CRM contacts", "CRM phones/emails"], shared),
                              ("crm_not_tagged_customer.csv", ["Skimmer name", "CRM id", "CRM name", "CRM tags"], untagged)):
        with open(out / name, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(hdr_)
            w.writerows(rows_)
    print(f"Skimmer customers {len(data)} | CRM contacts {len(contacts)}")
    print(f"touched by CRM sync {len(renamed)} (odd-looking names {sum(1 for r in renamed if r[5])})")
    print(f"Skimmer customers matching 2+ CRM contacts {len(shared)}")
    print(f"active Skimmer customers whose CRM contact lacks 'existing customer' {len(untagged)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
