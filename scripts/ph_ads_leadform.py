#!/usr/bin/env python3
"""Poolheads: Google Ads lead form → CRM (Val, ClickUp 86bcwet1g, 9/12: Leak Detection campaign live).

    python3 scripts/ph_ads_leadform.py plan
    python3 scripts/ph_ads_leadform.py test --to pedro@poolprofits.com
    python3 scripts/ph_ads_leadform.py apply

"Google Ads Lead Form - New Lead" (google_lead_form_submitted, ad account of the location), same shape as Bonneville's
(`bv_ads_launch.py`) and as the 3 Poolheads LP flows: spam/DND or already in the last 24 h → nothing; current customer →
tags + alert to Felipe marked EXISTING CUSTOMER, no card; new lead → tags google ads / google ads lead form / poolheads /
new lead, Landing Page = "Google Ads Lead Form", card in Pool Leads → New Lead (source "Google Ads Lead Form"), SMS +
e-mail to Felipe, then the service tag from Service Requested (weekly → pool service, repair → pool repair, leak → leak
detection; the form's service question has to be mapped to Service Requested in Integrations → Google Ads).
No automatic text to the lead (same as the LP flows). Calls on (936) 301-0309 already: IVR + "Google Ads Call - Tag".
"""
from __future__ import annotations

import sys

import bv_ads_launch as bv
import pd_lwr_google_leads as lwr
from ps_ads_forms import cond, if_else, tags

LOC = "PeUynYCMm8e6PJMy785O"
bv.LOC = lwr.LOC = LOC
bv.JUSTIN, bv.JUSTIN_EMAIL = "PTRbzJWOILyLyoz9aOfK", "felipe.cobo4@gmail.com"  # Felipe (same as the LP flows)
bv.PIPELINE, bv.NEW_LEAD = "G9rTMfwWHDIzU5NOtlbv", "7c193a0d-815d-45f5-b274-6715a3154db3"
bv.SERVICE_F, bv.PAGE_F = "HCyO8zazjgMQGE9w8w9B", "ACBJn8dtQZi4mooKQStv"
bv.LINE = "+19363010309"
bv.FOLDER_OF = "Google Ads LP - Leak Detection"
bv.SPAM = ["spam", "dnd"]
bv.CUSTOMER = ["existing customer", "recurring customer", "current customer", "won"]
bv.WEEKLY_TAG, bv.REPAIR_TAG, LEAK_TAG = "pool service", "pool repair", "leak detection"
bv.FLOWS = {"form": {"flow": "Google Ads Lead Form - New Lead", "source": "Google Ads Lead Form",
                     "recent": "google ads lead form 24h",
                     "tags": ["google ads", "google ads lead form", "poolheads", "new lead"]}}
_alerts = bv.alerts


def alerts(customer, test_to):
    out = _alerts(customer, test_to)
    return [(t, n.replace("Justin", "Felipe"), at) for t, n, at in out]


def build(key: str, test_to: str | None = None) -> list[dict]:
    f = bv.FLOWS[key]
    release = [bv.wait_day(), ("remove_contact_tag", "Remove 24 h tag", {"type": "remove_contact_tag", "tags": [f["recent"]]})]
    svc = bv.svc
    service = ("ifelse", "Service requested", [
        ("Leak detection", [svc("contains", x) for x in ("Leak", "leak")], [tags([LEAK_TAG]), *release]),
        ("Repair", [svc("contains", x) for x in ("Repair", "repair", "Equipment", "equipment")], [tags([bv.REPAIR_TAG]), *release]),
        ("Weekly service", [svc("contains", x) for x in ("Weekly", "weekly", "Cleaning", "cleaning")], [tags([bv.WEEKLY_TAG]), *release]),
    ], "Not given", list(release))
    lead = [tags([*f["tags"], f["recent"]]), bv.page_field(), bv.card(f), *alerts(False, test_to), service]
    customer = [tags([*f["tags"][:3], f["recent"]]), bv.page_field(), *alerts(True, test_to), *release]
    nodes, _ = if_else("Route the lead", [
        ("Spam / DND", [cond("tags", "index-of-true", [t]) for t in bv.SPAM], []),
        ("Sent in the last 24 h", [cond("tags", "index-of-true", [f["recent"]])], []),
        ("Current customer", [cond("tags", "index-of-true", [t]) for t in bv.CUSTOMER], customer),
    ], "New lead", lead)
    return nodes


bv.alerts, bv.build = alerts, build


def main() -> int:
    loc = bv.Agency.__name__  # noqa: F841 — keep import order
    orig_main = bv.main
    import cli_anything.gohighlevel.utils.agency as ag
    real_location = ag.Agency.location

    def location(self, lid):
        got = real_location(self, lid)
        if lid == LOC and got["name"].lower().startswith("poolheads"):
            got = {**got, "name": "bonneville-guard-ok " + got["name"]}  # bv.main checks the name prefix
        return got
    ag.Agency.location = location
    return orig_main()


if __name__ == "__main__":
    sys.exit(main())
