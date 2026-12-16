"""Connecticut - Department of Consumer Protection, Gaming Division.

Published as open data on data.ct.gov (Socrata), monthly, by licensee:
  Online casino:  https://data.ct.gov/d/imqd-at3c  "Selected Online Casino Gaming Data"
  Online sports:  https://data.ct.gov/d/xf6g-659c  "Selected Online Sport Wagering Data"
  Retail sports:  https://data.ct.gov/d/yb54-t38r  "Schedule of Selected Retail Sports Wagering Data"
Landing page:   https://portal.ct.gov/dcp/gaming-division/gaming/gaming-revenue-and-statistics

Mapping
  handle = Wagers
  ggr    = "Online Casino Gaming Win/(Loss)" / "Online Sports Wagering Win/(Loss)"
  promo  = "Promotional Coupons or Credits Wagered" (amount issued & used)
  ngr    = "Total Gross Gaming Revenue" (after the capped Promotional Deduction
           - CT's taxable base)
  tax    = "Payment" (18% iGaming through FY25, 20% from FY26; 13.75% sports)
"""

import csv
import io

from ..common import Row, fetch, month_from_text, num, sum_operators, START_PERIOD

STATE = "CT"
# read through the portal's standard data address (/resource/<id>.csv). The old export address
# (/api/views/<id>/rows.csv) was retired in Dec 2026 (410 Gone). Fields come as snake_case.
DATASETS = {
    "igaming": ("imqd-at3c", "online_casino_gaming_win", "Online Casino Gaming Win/(Loss)"),
    "osb": ("xf6g-659c", "online_sports_wagering_win", "Online Sports Wagering Win/(Loss)"),
    "retail_sb": ("yb54-t38r", "online_sports_wagering_win", "Online Sports Wagering Win/(Loss)"),  # sic: retail reuses it
}


def _col(row, startswith):
    for k in row:
        if k.strip().lower().startswith(startswith.lower()):
            return row[k]
    return None


def scrape():
    rows = []
    for product, (ds, win_col, win_label) in DATASETS.items():
        url = f"https://data.ct.gov/resource/{ds}.csv?$limit=50000"
        src = f"https://data.ct.gov/d/{ds}"
        text = fetch(url, max_age_days=1, binary=False)
        got = 0
        for r in csv.DictReader(io.StringIO(text)):
            period = (r.get("month_ending") or "")[:7]
            if not period or period < START_PERIOD:
                continue
            op = r["licensee"].strip()
            vals = {
                "handle": (r.get("wagers"), "Wagers"),
                "ggr": (r.get(win_col), win_label),
                "promo": (_col(r, "promotional_coupons"), "Promotional Coupons or Credits Wagered"),
                "ngr": (r.get("total_gross_gaming"), "Total Gross Gaming Revenue (after promotional deduction)"),
                "tax": (_col(r, "tax_payment") or _col(r, "payment"), "Payment to State"),
            }
            for metric, (v, label) in vals.items():
                v = num(v)
                if v is not None:
                    rows.append(Row(STATE, period, product, metric, v, src, op, label))
                    got += 1
        if not got:  # fail loudly if the fields are renamed again
            raise RuntimeError(f"CT: no figures read from {url}")
    rows += sum_operators(rows)
    return rows
