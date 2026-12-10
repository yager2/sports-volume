"""New Jersey - Division of Gaming Enforcement (DGE).

Monthly files (stable URL pattern on nj.gov; the njoag.gov landing pages are
behind a bot wall, but the documents themselves are plain downloads):
  Press release + statistics (statewide, by brand):
    https://www.nj.gov/oag/ge/docs/Financials/PressRelease<YYYY>/<Month><YYYY>.pdf
  Internet gaming gross revenue reports (per casino, DGE-105):
    https://www.nj.gov/oag/ge/docs/Financials/IGRTaxReturns/<YYYY>/<Month><YYYY>.pdf
  Sports wagering tax returns (per casino/racetrack, DGE-107):
    https://www.nj.gov/oag/ge/docs/Financials/SWRTaxReturns/<YYYY>/<Month><YYYY>.pdf

Mapping
  igaming  ggr   = "Internet Gaming Win" (press release; by brand too)
           tax   = "Total Internet Gaming Taxes" (GRT + Investment Alternative Tax)
           promo = sum over casinos of DGE-105 line 12 "Promotional Gaming
                   Credits Wagered for the Month - Internet"
  igaming_poker ggr = "Peer-to-Peer"
  osb      ggr   = "Online Sportsbook" gross revenue (by brand too)
           promo = sum of DGE-107 line 28 "Monthly Online Sportsbook
                   Promotional Gaming Credits Wagered"
           tax   = casino + racetrack online gross revenue tax + additional tax
           ngr   = sum of DGE-107 line 18 "Monthly Taxable Online Sportsbook
                   Gross Revenue"
  retail_sb ggr  = "Sportsbook Lounge"
  sb_total handle = "Sports Wagering Handle" on completed events (NJ does not
                   split handle online vs retail); ggr = Sports Wagering Revenue
"""

import re

from ..common import START_PERIOD, Row, fetch, month_name, num, numbers_in, pdf_text, periods

STATE = "NJ"
BASE = "https://www.nj.gov/oag/ge/docs/Financials"


def _first_after(text, label, start=0):
    """First money figure on the first line (at/after start) beginning with label."""
    # label must be followed directly by the figure (skips narrative sentences)
    for m in re.finditer(r"^\s*" + re.escape(label) + r":?(\s+[\$\(\d\-].*)$", text[start:], re.M | re.I):
        ns = numbers_in(m.group(1))
        if ns:
            return ns[0]
    return None


def _brand_table(text, header, product, period, url, rows):
    """Brand rows of a press-release comparison table: current month, and the
    same month a year earlier (second column) for months before brand tables
    were published (2024). A brand listed twice (e.g. Caesars Sportsbook at two
    licensees) is summed."""
    i = text.find(header)
    if i < 0:
        return
    j = text.find("Total:", i)
    cur, prev = {}, {}
    for line in text[i:j].splitlines():
        parts = re.split(r"\s{2,}", line.strip())
        if len(parts) < 4 or not re.match(r"^[A-Za-z]", parts[0]):
            continue
        if parts[0].lower().startswith(("brand", "casino")):
            continue
        cells = [p for p in parts[1:] if num(p) is not None or p.strip() == "-"]
        if not cells:
            continue
        name = parts[0].strip()
        cur[name] = cur.get(name, 0.0) + (num(cells[0]) or 0.0)
        if len(cells) > 1:
            prev[name] = prev.get(name, 0.0) + (num(cells[1]) or 0.0)
    label = f"{header.title()} - current month"
    for name, v in cur.items():
        rows.append(Row(STATE, period, product, "ggr", v, url, name, label))
    y, m = int(period[:4]), period[5:]
    py = f"{y - 1}-{m}"
    if py >= START_PERIOD and py < "2025-01":  # no brand table in 2024 releases
        for name, v in prev.items():
            rows.append(Row(STATE, py, product, "ggr", v, url, name,
                            f"{header.title()} - prior-year column of the {month_name(period)} {y} release"))


def _press(period, rows):
    y = period[:4]
    url = f"{BASE}/PressRelease{y}/{month_name(period)}{y}.pdf"
    t = pdf_text(fetch(url))
    m_end = t.find("YEAR-TO-DATE")  # month block comes first
    month_block = t[:m_end if m_end > 0 else len(t)]
    for label, product, metric in [
        ("Internet Gaming Win", "igaming", "ggr"),
        ("Peer-to-Peer", "igaming_poker", "ggr"),
        ("Online Sportsbook", "osb", "ggr"),
        ("Sportsbook Lounge", "retail_sb", "ggr"),
        ("Sports Wagering Revenue", "sb_total", "ggr"),
    ]:
        v = _first_after(month_block, label)
        if v is not None:
            rows.append(Row(STATE, period, product, metric, v, url, "TOTAL", label))
    # old layout (through ~Nov 2025): industry handle split online / retail
    # (includes futures). Taxes for these months come from the returns.
    hs = t.find("Handle Statistics")
    if hs > 0:
        blk = t[hs:hs + 1500]
        for pat, product in [(r"Internet \(On-Line\) Sports Wagering|Online", "osb"),
                             (r"On-site \(Retail\) Sports Wagering|Retail", "retail_sb"),
                             (r"Total Sports Wagering Handle|Total Handle", "sb_total")]:
            m = re.search(r"^\s*(?:" + pat + r")\s+\$?\s*([\d,]+)", blk, re.M)
            if m:
                rows.append(Row(STATE, period, product, "handle", num(m.group(1)), url, "TOTAL",
                                "Industry sports wagering handle (incl. futures)"))
    # new layout: taxes (month column is the first number)
    tx = t.find("GAMING TAX STATISTICS")
    if tx > 0:
        v = _first_after(t, "Total Internet Gaming Taxes", tx)
        if v is not None:
            rows.append(Row(STATE, period, "igaming", "tax", v, url, "TOTAL", "Total Internet Gaming Taxes"))
        online = 0.0
        found = False
        for m in re.finditer(r"^\s*[\d.]+% (Casino|Racetrack) (Online Gross Revenue|Additional) Tax(.*)$",
                             t[tx:], re.M):
            ns = numbers_in(m.group(3))
            if ns:
                online += ns[0]
                found = True
        if found:
            rows.append(Row(STATE, period, "osb", "tax", online, url, "TOTAL",
                            "Online Gross Revenue Tax + Additional Tax (casino + racetrack)"))
    # completed-events handle
    ce = t.find("COMPLETED EVENTS STATISTICS")
    if ce > 0:
        m = re.search(r"Total:\s*\$?\s*([\d,()\-]+)\s+\$?\s*[\d,()\-]+\s+[\d.()\-]+\s+\$?\s*([\d,()\-]+)", t[ce:])
        if m:
            rows.append(Row(STATE, period, "sb_total", "handle", num(m.group(2)), url, "TOTAL",
                            "Sports Wagering Handle (completed events, online + retail)"))
    _brand_table(t, "INTERNET GAMING WIN COMPARISON", "igaming", period, url, rows)
    # titled "ONLINE SPORTS WAGERING ..." until Nov 2025, "ONLINE SPORTSBOOK ..." from Dec 2025
    for h in ("ONLINE SPORTSBOOK GROSS REVENUE COMPARISON", "ONLINE SPORTS WAGERING GROSS REVENUE COMPARISON"):
        _brand_table(t, h, "osb", period, url, rows)


def _sum_line(text, pattern):
    """Sum a return-form line across every licensee's return. Only lines with
    a single figure count: the skin-detail pages repeat the same line number
    with one column per skin plus a total, which would double count."""
    tot, n = 0.0, 0
    for m in re.finditer(pattern + r"(.*)$", text, re.M | re.I):
        ns = numbers_in(m.group(1))
        if len(ns) == 1:
            tot += ns[-1]
            n += 1
        elif re.search(r"\s-\s*$", m.group(1)):
            n += 1
    return tot if n else None


def _has(rows, period, product, metric):
    return any(r.period == period and r.product == product and r.metric == metric and r.operator == "TOTAL"
               for r in rows)


def _returns(period, rows):
    y = period[:4]
    mn = month_name(period)
    try:
        u = f"{BASE}/IGRTaxReturns/{y}/{mn}{y}.pdf"
        t = pdf_text(fetch(u))
        if not _has(rows, period, "igaming", "tax"):
            v = _sum_line(t, r"^\s*\d+\s+Total Tax Required for this Month")
            if v is not None:
                rows.append(Row(STATE, period, "igaming", "tax", v, u, "TOTAL",
                                "Total Tax Required for this Month (sum of DGE-105)"))
        v = _sum_line(t, r"^\s*\d+\s+Promotional Gaming Credits Wagered for the Month - Internet")
        if v is not None:
            rows.append(Row(STATE, period, "igaming", "promo", v, u, "TOTAL",
                            "Promotional Gaming Credits Wagered - Internet (sum of DGE-105)"))
    except Exception:
        pass
    try:
        u = f"{BASE}/SWRTaxReturns/{y}/{mn}{y}.pdf"
        t = pdf_text(fetch(u))
        v = _sum_line(t, r"^\s*\d+\s+Monthly Online Sports(?:book| Wagering) Promotional Gaming Credits Wagered")
        if v is not None:
            rows.append(Row(STATE, period, "osb", "promo", v, u, "TOTAL",
                            "Monthly Online Sportsbook Promotional Gaming Credits Wagered (sum of DGE-107)"))
        for pat, prod, lab in [(r"^\s*\d+\s+Monthly Online Sports(?:book| Wagering) Gross Revenue\b", "osb", "Monthly Online Sportsbook Gross Revenue"),
                               (r"^\s*\d+\s+Monthly (?:Sportsbook Lounge|Retail Sports Wagering) Gross Revenue\b", "retail_sb", "Monthly Sportsbook Lounge Gross Revenue")]:
            if not any(r.period == period and r.product == prod and r.metric == "ggr" for r in rows):
                v = _sum_line(t, pat)
                if v is not None:
                    rows.append(Row(STATE, period, prod, "ggr", v, u, "TOTAL", lab + " (sum of DGE-107)"))
        if not _has(rows, period, "osb", "tax"):
            v = _sum_line(t, r"^\s*\d+\s+Total Online Sports(?:book| Wagering) Tax Payment for this Month")
            if v is not None:
                rows.append(Row(STATE, period, "osb", "tax", v, u, "TOTAL",
                                "Total Online Sports Wagering Tax Payment (sum of DGE-107)"))
        v = _sum_line(t, r"^\s*\d+\s+Monthly Taxable Online Sports(?:book| Wagering) Gross Revenue")
        if v is not None:
            rows.append(Row(STATE, period, "osb", "ngr", v, u, "TOTAL",
                            "Monthly Taxable Online Sportsbook Gross Revenue (sum of DGE-107)"))
    except Exception:
        pass


def scrape():
    rows = []
    for p in periods():
        try:
            _press(p, rows)
        except FileNotFoundError:
            continue  # not published yet
        _returns(p, rows)
    return rows
