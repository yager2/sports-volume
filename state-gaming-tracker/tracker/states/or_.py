"""Oregon - Oregon Lottery (online sports run by DraftKings under the Lottery).
Excludes tribal sports betting.

Source: the Lottery's public FilesAnywhere share "Oregon Lottery Sports Betting Reports"
  https://private.filesanywhere.com/guest/fs?v=906b648b8e65a9aa729e&C=915
One PDF per month ("<Month> <Year> Oregon Lottery Sports Betting Activity.pdf"), from
DraftKings' 'OR Monthly Bet Type Summary'. Summary line: Period | Turnover | GGR | Margin.
Turnover -> handle, GGR -> ggr. DraftKings is the only operator, so operator rows too.
The share only works in a browser session, so or_fetch.js (Playwright) downloads the files.
"""
import json
import os
import re
import subprocess

from ..common import CACHE_DIR, Row, START_PERIOD, month_from_text, pdf_text

STATE = "OR"
SHARE = "https://private.filesanywhere.com/guest/fs?v=906b648b8e65a9aa729e&C=915"
HERE = os.path.dirname(__file__)


def _num(s):
    v = float(re.sub(r"[^\d.]", "", s))
    return -v if s.strip().startswith(("(", "-")) else v


def parse(text):
    m = re.search(r"Summary\s+Period.*?\n\s*([A-Z][a-z]+ \d{4})\s+(\(?-?\$[\d,]+\)?)\s+(\(?-?\$[\d,]+\)?)", text, re.S)
    if not m:
        return None
    return month_from_text(m.group(1)), _num(m.group(2)), _num(m.group(3))


def scrape():
    dest = os.path.join(CACHE_DIR, "or")
    out = subprocess.run(["node", os.path.join(HERE, "or_fetch.js"), dest, START_PERIOD[:4]],
                         capture_output=True, text=True, timeout=1800)
    if out.returncode != 0:
        raise RuntimeError("Oregon download failed: " + out.stderr.strip()[-300:])
    rows = {}
    for line in out.stdout.splitlines():
        f = json.loads(line)
        with open(f["path"], "rb") as fh:
            got = parse(pdf_text(fh.read()))
        if not got or not got[0] or got[0] < START_PERIOD:
            continue
        period, handle, ggr = got
        src = f"{SHARE}#{f['name']}"
        for op in ("TOTAL", "DraftKings"):
            for metric, v, lab in (("handle", handle, "Turnover"), ("ggr", ggr, "GGR (turnover minus payouts)")):
                lab2 = lab + ("" if op == "TOTAL" else " (DraftKings is Oregon's only online operator)")
                rows[(period, op, metric)] = Row(STATE, period, "osb", metric, v, src, operator=op, label=lab2)
    return list(rows.values())
