"""Vermont - Department of Liquor and Lottery (DLL). Online-only sports
wagering (launched Jan 2024).

Monthly "DLL SPORTS WAGERING SUMMARY REPORT" PDF, listed per year:
  https://liquorandlottery.vermont.gov/monthly-sports-wagering-reports-<yyyy>
  (index of years: https://liquorandlottery.vermont.gov/monthly-reports)

  handle = Total Handle Receipts
  ggr    = DERIVED: Total Handle Receipts - Winning Payouts
  ngr    = Adjusted Gross Sports Wagering Revenue (after "Resettlements,
           Voids, Tax, Promo", which Vermont reports as one combined line,
           so promo alone is not available)
  tax    = Vermont Revenue Share (the state's contractual share of AGR)
"""

import re
from datetime import date

from ..common import Row, fetch, links, month_from_text, pdf_text, START_PERIOD

STATE = "VT"
BASE = "https://liquorandlottery.vermont.gov"
PAGE = BASE + "/monthly-sports-wagering-reports-{}"

LINES = {
    "Total Handle Receipts": "handle",
    "Less: Winning Payouts": "payouts",
    "Adjusted Gross Sports Wagering Revenue": "ngr",
    "Vermont Revenue Share": "tax",
}


def parse(text, url):
    m = re.search(r"MONTH\s+(\w+ \d{4})", text)
    period = month_from_text(m.group(1)) if m else None
    if not period or period < START_PERIOD:
        return []
    got = {}
    for line in text.splitlines():
        for lab, k in LINES.items():
            if line.strip().startswith(lab) and k not in got:
                mm = re.search(r"\(?\$\s*([\d,]+(?:\.\d+)?)\)?", line)
                if mm:
                    v = float(mm.group(1).replace(",", ""))
                    got[k] = -v if mm.group(0).startswith("(") else v
    rows = []
    names = {"handle": "Total Handle Receipts", "ngr": "Adjusted Gross Sports Wagering Revenue",
             "tax": "Vermont Revenue Share"}
    for k, lab in names.items():
        if k in got:
            rows.append(Row(STATE, period, "osb", k, got[k], url, label=lab))
    if "handle" in got and "payouts" in got:
        rows.append(Row(STATE, period, "osb", "ggr", got["handle"] - got["payouts"], url,
                        label="DERIVED: Total Handle Receipts - Winning Payouts"))
    return rows


def scrape():
    rows = {}
    for yr in range(max(2024, int(START_PERIOD[:4])), date.today().year + 1):
        try:
            html = fetch(PAGE.format(yr), max_age_days=0.5, binary=False)
        except FileNotFoundError:
            continue
        for u in links(html, r"SW_?Exec_?Sum_?Rpt.*\.pdf$", BASE):
            for r in parse(pdf_text(fetch(u, max_age_days=30)), u):
                rows[(r.period, r.metric)] = r
    return list(rows.values())
