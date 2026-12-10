"""Tennessee - Sports Wagering Council (SWC). Online-only market.

Monthly report (PDF + CSV): https://www.tn.gov/swac/reports.html

Tennessee taxes HANDLE (1.85% privilege tax), not revenue, so the SWC does
not publish GGR, promos or taxable revenue - only:
  handle = "Gross Handle" (Gross Wagers less Adjustments, i.e. voids/cancels)
  tax    = "Privilege Tax Assessed"
"""

import csv
import io
import re

from ..common import Row, fetch, links, month_from_text, num, START_PERIOD

STATE = "TN"
INDEX = "https://www.tn.gov/swac/reports.html"


def _regulator():
    html = fetch(INDEX, max_age_days=0.5, binary=False)
    rows = []
    for u in links(html, r"\.csv$", "https://www.tn.gov"):
        text = fetch(u, binary=False)
        lines = list(csv.reader(io.StringIO(text)))
        title = " ".join(",".join(l) for l in lines[:6])
        m = re.search(r"REPORT:?\s*([A-Za-z]+)\s*(\d{4})", title, re.I)
        period = month_from_text(f"{m.group(1)} {m.group(2)}") if m else None
        if not period:
            # older files: "December 1 - December 31" + year in URL
            y = re.search(r"/(20\d\d)/", u)
            mm = re.search(r"([A-Za-z]+)\s+1\s*-", title)
            period = month_from_text(f"{mm.group(1)} {y.group(1)}") if (y and mm) else None
        if not period or period < START_PERIOD:
            continue
        for l in lines:
            lab = re.sub(r"^[^A-Za-z]*(?:o[^A-Za-z]+)?", "", l[0]).strip() if l else ""  # bullet "o" + mojibake
            v = next((num(x) for x in l[1:] if num(x) is not None), None)
            if v is None:
                continue
            if lab.lower() == "gross handle":
                rows.append(Row(STATE, period, "osb", "handle", v, u, "TOTAL", "Gross Handle (gross wagers less adjustments)"))
            elif lab.lower().startswith("privilege tax"):
                rows.append(Row(STATE, period, "osb", "tax", v, u, "TOTAL", "Privilege Tax Assessed (1.85% of handle)"))
    return rows


def scrape():
    """Regulator first; Covers.com (secondary) fills newer months if the site fails."""
    from ..secondary import fallback
    return fallback(STATE, "Tennessee", "Tennessee Sports Wagering Council", _regulator, metrics=("handle",))
