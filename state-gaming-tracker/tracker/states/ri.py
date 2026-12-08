"""Rhode Island - Rhode Island Lottery. The Lottery itself runs sports betting
(Sportsbook Rhode Island: 2 casinos + one statewide mobile app) and iGaming
(Bally's, launched March 2024).

Fiscal-year PDFs on the Lottery's financials page:
  https://www.rilot.com/en-us/about-us/financials.html
  Sports: SportsbookSummaryFY<yyyy>.pdf  (FY2024: SportsbookWebsiteData06.2024.pdf)
          "Sports Book Revenue by Facility" - Twin River / Tiverton Casino /
          Online (Mobile) / Combined; Write, Payout, Book Revenue (accrual).
  iGaming: iGamingWebsiteDataFY<yyyy>.pdf (FY2024: iGamingWebsiteData2024.pdf)
          iSlots / iTables / Combined; Wagers, Prizes, Net Gaming Revenue.

Mapping:
  handle = Write / Wagers
  ggr    = Book Revenue / "Net Gaming Revenue" (both = handle - payouts/prizes;
           "before any commissions, operating or allocable expenses")
  iGaming ngr = ggr: RI reports no promotional deduction for iGaming.
"""

import re

from ..common import Row, fetch, links, month_from_text, numbers_in, pdf_text, START_PERIOD

STATE = "RI"
PAGE = "https://www.rilot.com/en-us/about-us/financials.html"
BASE = "https://www.rilot.com"

SB_COLS = [("retail_sb", "Twin River"), ("retail_sb", "Tiverton Casino"),
           ("osb", "TOTAL"), ("sb_total", "TOTAL")]
IG_COLS = [("igaming_slots", "TOTAL"), ("igaming_tables", "TOTAL"), ("igaming", "TOTAL")]
MON = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d\d"


def parse(text, url, cols, labels):
    rows = []
    for line in text.splitlines():
        segs = re.split(f"({MON})", line)
        # segs = [pre, MON, body, MON, body, ...]
        if len(segs) < 2 * len(cols) + 1:
            continue
        for k, (prod, op) in enumerate(cols):
            tok, body = segs[1 + 2 * k], segs[2 + 2 * k]
            nums = numbers_in(body)
            if len(nums) < 3:
                continue
            mon, yy = tok.split()
            period = month_from_text(f"{mon} 20{yy}")
            if not period or period < START_PERIOD:
                continue
            handle, paid, rev = nums[:3]
            if handle == 0 and rev == 0:
                continue
            rows.append(Row(STATE, period, prod, "handle", handle, url, operator=op, label=labels[0]))
            rows.append(Row(STATE, period, prod, "ggr", rev, url, operator=op, label=labels[1]))
            if prod.startswith("igaming"):
                rows.append(Row(STATE, period, prod, "ngr", rev, url, operator=op,
                                label=labels[1] + " (no promo deduction reported, so NGR = GGR)"))
    return rows


def scrape():
    html = fetch(PAGE, max_age_days=0.5, binary=False)
    rows = []
    for u in links(html, r"/financial/(Sportsbook(Summary|WebsiteData)|iGamingWebsiteData)[^/]*\.pdf$", BASE):
        fy = re.search(r"(20\d\d)\.pdf$", u)
        if fy and int(fy.group(1)) < int(START_PERIOD[:4]):
            continue
        text = pdf_text(fetch(u, max_age_days=7))
        if "iGaming" in u:
            rows += parse(text, u, IG_COLS, ("Wagers (Accrual)", "Net Gaming Revenue (wagers - prizes)"))
        else:
            got = parse(text, u, SB_COLS, ("Write (Accrual)", "Book Revenue (write - payout)"))
            rows += got
            # retail total = the two casinos
            agg = {}
            for r in got:
                if r.product == "retail_sb":
                    agg[(r.period, r.metric)] = agg.get((r.period, r.metric), 0) + r.value
            rows += [Row(STATE, p, "retail_sb", m, v, u, label="Twin River + Tiverton Casino")
                     for (p, m), v in agg.items()]
    return rows
