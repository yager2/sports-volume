"""New York - State Gaming Commission. Mobile sports wagering, one Excel
workbook per operator (plus a statewide one), one sheet per fiscal year
(April-March).

Page: https://gaming.ny.gov/revenue-reports
Links like /statewide-sports-wagering-monthly-report-excel redirect to
/system/files/documents/<yyyy>/<mm>/monthly-mobile-sports-wagering-report-<op>.xlsx
Columns: Month | Handle | GGR | Net Revenue to Platform Provider |
         Prior Period Adjustments, Fines & Penalties | Net Revenue to Education
Tax = "Net Revenue to Education" (51% of GGR plus any adjustments / fines).
Only mobile is published here; retail sportsbooks are reported inside each
casino's own gaming report and are not split out.
"""
import io
import re
from datetime import datetime

import openpyxl

from ..common import Row, START_PERIOD, fetch

STATE = "NY"
PAGE = "https://gaming.ny.gov/revenue-reports"
BASE = "https://gaming.ny.gov/"
FILES = {
    None: "statewide-sports-wagering",
    "Bally Bet": "ballybet",
    "BetMGM": "betmgm",
    "Caesars Sportsbook": "caesars-sport-book",
    "DraftKings": "draftkings-sport-book",
    "Fanatics": "fanatics",
    "FanDuel": "fanduel",
    "Resorts World Bet": "resorts-world-bet",
    "BetRivers (Rush Street)": "rush-street-interactive",
    "WynnBET": "wynn-interactive",
}


def _num(v):
    if isinstance(v, (int, float)):
        return float(v)
    return None


def parse(body, url, operator):
    wb = openpyxl.load_workbook(io.BytesIO(body), data_only=True, read_only=True)
    rows = []
    for ws in wb.worksheets:
        cols = None
        for r in ws.iter_rows(values_only=True):
            cells = [c for c in r]
            if cols is None:
                if any(isinstance(c, str) and c.strip() == "Month" for c in cells):
                    i = next(k for k, c in enumerate(cells) if isinstance(c, str) and c.strip() == "Month")
                    nums = [k for k in range(i + 1, len(cells)) if cells[k] not in (None, "")]
                    cols = (i, nums)
                continue
            i, nums = cols
            d = cells[i] if i < len(cells) else None
            if not isinstance(d, datetime):
                continue
            period = f"{d.year}-{d.month:02d}"
            if period < START_PERIOD:
                continue
            v = [_num(cells[k]) if k < len(cells) else None for k in nums]
            if len(v) < 5 or v[0] is None or v[1] is None:
                continue
            handle, ggr, edu = v[0], v[1], v[4]
            op = operator or "TOTAL"
            rows.append(Row(STATE, period, "osb", "handle", handle, url, operator=op, label="Mobile Sports Wagering Handle"))
            rows.append(Row(STATE, period, "osb", "ggr", ggr, url, operator=op, label="Mobile Sports Wagering GGR"))
            if edu is not None:
                rows.append(Row(STATE, period, "osb", "tax", edu, url, operator=op,
                                label="Net Revenue to Education (51% of GGR + adjustments)"))
    return rows


def scrape():
    out = {}
    for op, slug in FILES.items():
        url = f"{BASE}{slug}-monthly-report-excel"
        try:
            body = fetch(url, max_age_days=1)
        except Exception:
            if op is None:
                raise
            continue
        for r in parse(body, url, op):
            out[(r.period, r.product, r.operator, r.metric)] = r
    return list(out.values())
