#!/usr/bin/env python3
"""Daily VPN Gate SSTP clean-node pull.

Fetches the public server list page (the only official source that carries
MS-SSTP hostnames/ports), keeps rows that
  * publish an explicit SSTP hostname:port, and
  * have at most MAX_SESSIONS current VPN sessions (clean nodes),
and writes three list formats plus an index page into docs/.

The page only ever shows ~100 of the several thousand registered relays
(anti-DoS partial list, rotating), so this is a daily snapshot of the
visible subset, never the full registry.

Exit codes: 0 ok (even if zero clean nodes), 3 fetch/parse failure
(nothing written, previous lists stay in place).
"""

import html as html_lib
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

PAGE_URL = os.environ.get("VG_PAGE_URL", "https://www.vpngate.net/en/")
MAX_SESSIONS = int(os.environ.get("MAX_SESSIONS", "10"))
DOCS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def fetch_page():
    local = os.environ.get("VG_HTML_FILE")
    if local:  # offline parser test against a saved snapshot
        with open(local, encoding="utf-8", errors="replace") as f:
            return f.read()
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(PAGE_URL, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:  # noqa: BLE001 - report and retry
            last_err = e
            print(f"fetch attempt {attempt + 1} failed: {e}", flush=True)
            time.sleep(10)
    raise RuntimeError(f"could not fetch {PAGE_URL}: {last_err}")


def parse_rows(page):
    """Return list of dicts: country, ip, sessions, sstp_host, sstp_port."""
    rows = []
    for chunk in re.split(r"<tr[^>]*>", page):
        if "vg_table_row_" not in chunk or "sessions" not in chunk:
            continue
        cells = re.split(r"<td class='vg_table_row_[01]'[^>]*>", chunk)[1:]
        if len(cells) < 8:
            continue
        sess_m = re.search(r"([\d,]+) sessions", cells[2])
        ip_m = re.search(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b", cells[1])
        if not sess_m or not ip_m:
            continue
        country = re.sub(r"<[^>]+>", " ", cells[0])
        country = html_lib.unescape(re.sub(r"\s+", " ", country)).strip()
        sstp_host = sstp_port = None
        m = re.search(
            r"SSTP Hostname\s*:\s*(?:<[^>]+>)*\s*([a-z0-9.\-]+)(?::(\d+))?",
            cells[7],
        )
        if m:
            sstp_host = m.group(1)
            # No port shown means the default SSTP port 443 (official
            # howto: append ":port" only when it is not 443).
            sstp_port = int(m.group(2)) if m.group(2) else 443
        rows.append({
            "country": country,
            "ip": ip_m.group(1),
            "sessions": int(sess_m.group(1).replace(",", "")),
            "sstp_host": sstp_host,
            "sstp_port": sstp_port,
        })
    return rows


def main():
    try:
        page = fetch_page()
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 3
    rows = parse_rows(page)
    print(f"rows parsed: {len(rows)}")
    if len(rows) < 50:
        print("ERROR: suspiciously few rows, page structure may have "
              "changed; keeping previous lists", file=sys.stderr)
        return 3

    with_port = [r for r in rows if r["sstp_host"] and r["sstp_port"]]
    clean = [r for r in with_port if r["sessions"] <= MAX_SESSIONS]
    seen, deduped = set(), []
    for r in sorted(clean, key=lambda x: (x["sessions"], x["ip"])):
        key = f"{r['ip']}:{r['sstp_port']}"
        if key not in seen:
            seen.add(key)
            deduped.append(r)
    print(f"sstp available: {len(with_port)}, "
          f"clean (sessions<={MAX_SESSIONS}): {len(deduped)}")

    os.makedirs(DOCS, exist_ok=True)
    outputs = {
        "sstp_ipport.txt": [f"{r['ip']}:{r['sstp_port']}" for r in deduped],
        "sstp_links.txt": [
            f"sstp://vpn:vpn@{r['sstp_host']}:{r['sstp_port']}"
            for r in deduped
        ],
        "sstp_ipport_userpass.txt": [
            f"{r['ip']}:{r['sstp_port']}:vpn:vpn" for r in deduped
        ],
    }
    for name, lines in outputs.items():
        with open(os.path.join(DOCS, name), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + ("\n" if lines else ""))

    now_utc = datetime.now(timezone.utc)
    now_bj = now_utc + timedelta(hours=8)
    trs = "\n".join(
        f"<tr><td>{html_lib.escape(r['country'])}</td><td>{r['ip']}</td>"
        f"<td>{html_lib.escape(r['sstp_host'])}:{r['sstp_port']}</td>"
        f"<td>{r['sessions']}</td></tr>"
        for r in deduped
    )
    index = f"""<!doctype html><meta charset="utf-8">
<title>VPN Gate SSTP clean nodes</title>
<h1>VPN Gate SSTP clean nodes</h1>
<p>Updated: {now_bj:%Y-%m-%d %H:%M} Beijing ({now_utc:%Y-%m-%d %H:%M} UTC)
· scanned {len(rows)} visible rows · {len(with_port)} with SSTP
· {len(deduped)} clean (sessions &le; {MAX_SESSIONS})</p>
<p>The official page shows only ~100 of several thousand registered relays
(rotating subset); this is a daily snapshot, not the full registry.</p>
<table border="1" cellspacing="0" cellpadding="4">
<tr><th>Country</th><th>IP</th><th>SSTP hostname:port</th><th>Sessions</th></tr>
{trs}
</table>
<p>Lists: <a href="sstp_ipport.txt">sstp_ipport.txt</a> ·
<a href="sstp_links.txt">sstp_links.txt</a> ·
<a href="sstp_ipport_userpass.txt">sstp_ipport_userpass.txt</a></p>
"""
    with open(os.path.join(DOCS, "index.html"), "w", encoding="utf-8") as f:
        f.write(index)
    print("wrote docs/: " + ", ".join(outputs) + ", index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
