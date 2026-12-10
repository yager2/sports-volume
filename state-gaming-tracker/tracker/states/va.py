"""Virginia - Virginia Lottery. Online + retail (3 casinos) sports betting,
reported together.

The Lottery files a monthly "Sports Betting Report" letter with the General
Assembly (Code of Virginia 58.1-4031):
  https://rga.lis.virginia.gov/Published/<year>/RD<n>        (landing page)
  https://rga.lis.virginia.gov/Published/<year>/RD<n>/PDF    (the letter)
The site has no machine-readable list, so known report numbers are kept in
SEEDS and new ones are found by checking the titles of the following RD
numbers.

"Virginia aggregate numbers" table, month column:
  handle = Total wagers
  promo  = Noncash Winnings (eligible promotions) - deductible only in an
           operator's first 12 months, so usually ~0 now
  ggr    = DERIVED: Total wagers - Winnings - Void and Cancelled wagers
  ngr    = Total, Virginia Adjusted Gross Revenues (taxable)
  tax    = Total Taxes (15%)
"""

import re

from ..common import Row, fetch, month_from_text, pdf_text, START_PERIOD

STATE = "VA"
BASE = "https://rga.lis.virginia.gov/Published/{}/RD{}"
SEEDS = {  # (published year, RD number) -> report month
    (2024, 178): "2024-01", (2024, 226): "2024-02", (2024, 248): "2024-03", (2024, 283): "2024-04",
    (2024, 340): "2024-05", (2024, 417): "2024-06", (2024, 476): "2024-07", (2024, 607): "2024-08",
    (2024, 754): "2024-09", (2024, 888): "2024-10", (2025, 5): "2024-11", (2025, 146): "2024-12",
    (2025, 198): "2025-01", (2025, 232): "2025-02", (2025, 265): "2025-03", (2025, 283): "2025-04",
    (2025, 390): "2025-05", (2025, 422): "2025-06", (2025, 487): "2025-07", (2025, 578): "2025-08",
    (2025, 752): "2025-09", (2025, 926): "2025-10", (2025, 1049): "2025-11", (2026, 220): "2025-12",
    (2026, 267): "2026-01", (2026, 289): "2026-02", (2026, 325): "2026-03", (2026, 353): "2026-04",
    (2026, 458): "2026-05", (2026, 476): "2026-06", (2026, 532): "2026-07", (2026, 621): "2026-08",
}
PROBE = 400  # RD numbers to check past the newest known one


def _title(year, n):
    """Title of an RD page; '' if the number is not (yet) used. Unused numbers
    answer 200 'Invalid Report', so those are re-checked daily, not cached."""
    u = BASE.format(year, n)
    for age in (None, 1):
        try:
            html = fetch(u, max_age_days=age, binary=False)
        except Exception:
            return ""
        m = re.search(r"<title>([^<]*)", html)
        t = m.group(1).strip() if m else ""
        if t and "Invalid Report" not in t:
            return t
    return ""


def _discover():
    found = dict(SEEDS)
    from datetime import date
    this_year = date.today().year
    for year in sorted({y for y, _ in SEEDS} | {this_year}):
        known = [n for (y, n) in SEEDS if y == year]
        start = max(known) + 1 if known else 1
        if year < this_year and year != max(y for y, _ in SEEDS):
            continue
        misses = 0
        for n in range(start, start + PROBE):
            t = _title(year, n)
            misses = 0 if t else misses + 1
            if misses > 60:
                break
            m = re.search(r"Lottery (\w+ \d{4}) Sports Betting Report", t)
            if m:
                found[(year, n)] = month_from_text(m.group(1))
    return found


def _first_money(line):
    m = re.search(r"\$\s*([\d,]+(?:\.\d\d)?)", line)
    return float(m.group(1).replace(",", "")) if m else None


def parse(text, url, period):
    want = {
        "handle": r"^\s*Total wagers",
        "winnings": r"^\s*Winnings",
        "promo": r"^\s*Noncash Winnings",
        "void": r"^\s*Void and Cancell?ed",
        "ngr": r"^\s*Total,? Virginia Adjusted Gross Revenue",
        "tax": r"^\s*Total Taxes",
    }
    got = {}
    for line in text.splitlines():
        for k, pat in want.items():
            if k not in got and re.search(pat, line, re.I):
                v = _first_money(line)
                if v is not None:
                    got[k] = v
    # The "Total Taxes" table is cash collected the FOLLOWING month (and can include
    # audit catch-up for earlier periods). The tax on this month's activity is in the
    # text: "total sports betting tax collections in <Month> were $X".
    flat = re.sub(r"\s+", " ", text)
    m = re.search(r"tax collections in \w+ (?:\d{4} )?were \$([\d,]+\.?\d*)", flat, re.I)
    tax_label = "Total Taxes (collected the following month)"
    if m:
        got["tax"] = float(m.group(1).replace(",", ""))
        tax_label = "Sports betting tax on the month's activity (15% of adjusted gross revenue)"
    rows = []
    labels = {"handle": "Total wagers", "promo": "Noncash Winnings (eligible promotions)",
              "ngr": "Total, Virginia Adjusted Gross Revenues (taxable)", "tax": tax_label}
    for k, lab in labels.items():
        if k in got:
            rows.append(Row(STATE, period, "sb_total", k, got[k], url, label=lab))
    if all(k in got for k in ("handle", "winnings")):
        rows.append(Row(STATE, period, "sb_total", "ggr",
                        got["handle"] - got["winnings"] - got.get("void", 0), url,
                        label="DERIVED: Total wagers - Winnings - Void and Cancelled wagers"))
    return rows


def scrape():
    rows = []
    for (year, n), period in sorted(_discover().items()):
        if not period or period < START_PERIOD:
            continue
        u = BASE.format(year, n) + "/PDF"
        rows += parse(pdf_text(fetch(u)), u, period)
    return rows
