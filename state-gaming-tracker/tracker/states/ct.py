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
DATASETS = {
    "igaming": ("imqd-at3c", "Online Casino Gaming Win/(Loss)"),
    "osb": ("xf6g-659c", "Online Sports Wagering Win/(Loss)"),
    "retail_sb": ("yb54-t38r", "Online Sports Wagering Win/(Loss)"),  # sic: retail file reuses the header
}


def _col(row, startswith):
    for k in row:
        if k.strip().lower().startswith(startswith.lower()):
            return row[k]
    return None


def scrape():
    rows = []
    for product, (ds, win_col) in DATASETS.items():
        url = f"https://data.ct.gov/api/views/{ds}/rows.csv?accessType=DOWNLOAD"
        src = f"https://data.ct.gov/d/{ds}"
        text = fetch(url, max_age_days=1, binary=False)
        for r in csv.DictReader(io.StringIO(text)):
            period = month_from_text(r["Month Ending"])
            if not period or period < START_PERIOD:
                continue
            op = r["Licensee"].strip()
            vals = {
                "handle": (r.get("Wagers"), "Wagers"),
                "ggr": (_col(r, "Online") if win_col not in r else r[win_col], win_col),
                "promo": (_col(r, "Promotional Coupons"), "Promotional Coupons or Credits Wagered"),
                "ngr": (r.get("Total Gross Gaming Revenue"), "Total Gross Gaming Revenue (after promotional deduction)"),
                "tax": (_col(r, "Payment"), "Payment to State"),
            }
            for metric, (v, label) in vals.items():
                v = num(v)
                if v is not None:
                    rows.append(Row(STATE, period, product, metric, v, src, op, label))
    rows += sum_operators(rows)
    return rows
