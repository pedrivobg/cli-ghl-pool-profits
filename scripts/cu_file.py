#!/usr/bin/env python3
"""Any ClickUp attachment link (t<ws>.p.clickup-attachments.com/...) → signed URL + local file (Pedro 9/12).

Private attachments redirect to a login page. The frontdoor host (where the proxy injects Pedro's session token, same as
cu_mark_read.py) answers /attachments/v1/.../utils/authz_token with a 302 to the file + ?authz_token=… (valid ~25 min, no
login). Works for chat link previews (video pasted as a link), task/comment attachments and voice notes.

  python3 scripts/cu_file.py <attachment url> [--out DIR] [--link-only]
"""
from __future__ import annotations

import argparse
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from cu_mark_read import HOST, WS  # noqa: E402


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # noqa: D401
        return None


def signed(url: str) -> str:
    base = url.split("?")[0]
    q = urllib.parse.quote(base, safe="")
    req = urllib.request.Request(f"{HOST}/attachments/v1/data/workspaces/{WS}/utils/authz_token?cf_url={q}",
                                 headers={"authorization": "Bearer proxy-injected"})
    try:
        urllib.request.build_opener(_NoRedirect).open(req, timeout=30)
    except urllib.error.HTTPError as e:
        loc = e.headers.get("location", "")
        if e.code in (301, 302) and "authz_token=" in loc:
            return loc
        raise SystemExit(f"no signed link ({e.code}): {loc[:120]} — ClickUp session token expired? (cu_mark_read.py)")
    raise SystemExit("no redirect from authz_token")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--out", default=os.environ.get("CU_FILE_DIR", "/tmp/cu_files"))
    ap.add_argument("--link-only", action="store_true")
    a = ap.parse_args()
    link = signed(a.url)
    print("SIGNED:", link)
    if a.link_only:
        return 0
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, urllib.parse.unquote(a.url.split("?")[0].rsplit("/", 1)[-1]))
    urllib.request.urlretrieve(link, path)
    print(f"downloaded {path} ({os.path.getsize(path)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
