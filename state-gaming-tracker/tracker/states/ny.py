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

Months after the latest monthly report are filled from the weekly reports that
ny-weekly/ collects (ny-weekly/data/ny_weekly.csv, same Commission, week ending
Sunday), split into calendar months by tracker.weekly.to_months and labelled
DERIVED / ESTIMATE until the official month replaces them. Back-test, Jan 2025 to
Nov 2026 (23 months): weekly-built handle within ~1% of the monthly report per
operator, GGR within ~3-4% (the weeks straddling month ends are split evenly by day).
Tax for those months = 51% of GGR (the statutory rate, no adjustments).
"""
import csv
import os
from datetime import date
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


WEEKLY_CSV = os.path.join(os.path.dirname(__file__), "..", "..", "..", "ny-weekly", "data", "ny_weekly.csv")
WEEKLY_URL = "https://gaming.ny.gov/revenue-reports"
# weekly-report operator name -> monthly-report operator name (theScore Bet runs the
# licence the monthly files still call "wynn-interactive"; handle matches within ~2%)
WEEKLY_NAMES = {"Statewide": "TOTAL", "Caesars": "Caesars Sportsbook",
                "BetRivers": "BetRivers (Rush Street)", "theScore Bet": "WynnBET"}
TAX_RATE = 0.51


def weekly_rows(after, path=WEEKLY_CSV):
    """Rows for months after `after` (the latest monthly report) from the weekly reports."""
    from ..weekly import to_months
    if not os.path.exists(path):
        return []
    weeks = {}
    for r in csv.DictReader(open(path, newline="")):
        try:
            v = {"handle": float(r["handle"]), "ggr": float(r["ggr"])}
        except (TypeError, ValueError):
            continue
        weeks.setdefault(r["operator"], []).append((date.fromisoformat(r["week_end"]), 7, v))
    rows = []
    for wop, wk in weeks.items():
        op = WEEKLY_NAMES.get(wop, wop)
        for period, (vals, label, _) in to_months(sorted(wk), "mobile sports wagering",
                                                   "NY Gaming Commission weekly reports").items():
            if period <= after or period < START_PERIOD:
                continue
            rows.append(Row(STATE, period, "osb", "handle", vals["handle"], WEEKLY_URL, operator=op, label=label))
            rows.append(Row(STATE, period, "osb", "ggr", vals["ggr"], WEEKLY_URL, operator=op, label=label))
            rows.append(Row(STATE, period, "osb", "tax", round(vals["ggr"] * TAX_RATE, 2), WEEKLY_URL, operator=op,
                            label="ESTIMATE: pending the official monthly report; 51% of GGR from the weekly reports"))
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
    last = max((k[0] for k in out if k[2] == "TOTAL"), default="0000-00")
    for r in weekly_rows(last):
        out.setdefault((r.period, r.product, r.operator, r.metric), r)
    return list(out.values())
