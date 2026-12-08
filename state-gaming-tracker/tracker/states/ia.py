"""Iowa - Racing and Gaming Commission (IRGC). Online + retail sports wagering.

Monthly PDF "SPORTS WAGERING REVENUE REPORT -- <MONTH YYYY>" by casino licensee:
  https://irgc.iowa.gov/publications-reports/sports-wagering-revenue
Earlier fiscal years (one PDF per FY holding every month):
  https://irgc.iowa.gov/publications-reports/sports-wagering-revenue/archived-sports-revenue

Iowa taxes "net receipts" (handle - payouts) at 6.75%. Promotional play is
not reported separately, so only handle, GGR (= net receipts) and tax exist.
  handle = INTERNET HANDLE / RETAIL HANDLE / SPORTS WAGERING HANDLE
  ggr    = INTERNET NET RECEIPTS / RETAIL NET RECEIPTS / SPORTS WAGERING NET RECEIPTS
  tax    = STATE TAX (reported for all sports wagering combined)
Figures are the "Totals" column of the casino report.

Operators: the "ONLINE SPORTS WAGERING BY OPERATOR" table gives online
handle and net receipts per operating company (legal entity, e.g. "Crown IA
Gaming, LLC" = DraftKings; see tracker/operators.py). Company names wrap over
several header lines, so columns are identified by known entity-name keys,
ordered left to right; a block with an unrecognised name is skipped with a
warning rather than mis-assigned.
"""

import re

from ..common import Row, fetch, month_from_text, numbers_in, pdf_text, START_PERIOD

STATE = "IA"
BASE = "https://irgc.iowa.gov"
# archive first, so a monthly file overrides the same month in an FY file
PAGES = [BASE + "/publications-reports/sports-wagering-revenue/archived-sports-revenue",
         BASE + "/publications-reports/sports-wagering-revenue"]

LINES = {
    "INTERNET HANDLE": ("osb", "handle"),
    "INTERNET NET RECEIPTS": ("osb", "ggr"),
    "RETAIL HANDLE": ("retail_sb", "handle"),
    "RETAIL NET RECEIPTS": ("retail_sb", "ggr"),
    "SPORTS WAGERING HANDLE": ("sb_total", "handle"),
    "SPORTS WAGERING NET RECEIPTS": ("sb_total", "ggr"),
    "STATE TAX": ("sb_total", "tax"),
}


def _report_links():
    out = []
    for page in PAGES:
        html = fetch(page, max_age_days=0.5, binary=False)
        for m in re.finditer(r'<a[^>]+href="(/media/\d+/download[^"]*)"[^>]*>(.*?)</a>', html, re.S):
            title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
            if not re.search(r"Sports Wagering Revenue$", title, re.I) or "FYTD" in title:
                continue
            fy = re.search(r"Fiscal Year (\d{4})", title)
            if fy and int(fy.group(1)) < int(START_PERIOD[:4]):
                continue  # FY N covers Jul N-1 .. Jun N
            per = month_from_text(title)
            if per and per < START_PERIOD:
                continue
            out.append(BASE + m.group(1).replace("&amp;", "&"))
    return out


def parse(text, url):
    rows = []
    parts = re.split(r"SPORTS WAGERING REVENUE REPORT\s*--\s*", text)
    for part in parts[1:]:
        period = month_from_text(part.split("\n", 1)[0])
        if not period or period < START_PERIOD:
            continue  # FYTD sections have no month
        body = part.split("BY OPERATOR", 1)[0]
        i = body.find("Totals")
        if i < 0:
            continue
        for line in body[i:].splitlines():
            lab = re.match(r"\s*([A-Z][A-Z ]+?)\s{2,}", line)
            if not lab or lab.group(1) not in LINES:
                continue
            nums = numbers_in(line)
            if not nums:
                continue
            prod, metric = LINES[lab.group(1)]
            rows.append(Row(STATE, period, prod, metric, nums[-1], url,
                            label=f"{lab.group(1).title()} (Totals column)"))
        rows += parse_operators(part, period, url)
    return rows


# entity-name key (as printed on the first header line) -> name stored as operator
ENTITIES = [
    (r"\bAmerican\b", "American Wagering Inc."),
    (r"Bally's", "Bally's Management Group, LLC"),
    (r"Betfair", "Betfair Interactive US LLC"),
    (r"BetMGM", "BetMGM, LLC"),
    (r"Betfred", "Betfred Sports (Iowa) LLC"),
    (r"BlueBet", "BlueBet Iowa LLC"),
    (r"Circa", "Circa Sports Iowa LLC"),
    (r"Crown", "Crown IA Gaming, LLC"),
    (r"Digital\s+Gaming", "Digital Gaming Corporation USA"),
    (r"Dubuque\s+Racing", "Dubuque Racing Association, Ltd."),
    (r"Elite\s+Hospitality", "Elite Hospitality Group, LLC"),
    (r"FBG", "FBG Iowa LLC"),
    (r"Hillside", "Hillside (Iowa) LLC"),
    (r"Penn\s+Sports", "Penn Sports Interactive, LLC"),
    (r"PointsBet", "PointsBet Iowa, LLC"),
    (r"Rush\s+Street", "Rush Street Interactive IA, LLC"),
    (r"SBOpco", "SBOpco, LLC"),
    (r"SCE", "SCE Partners, LLC"),
    (r"Sports\s+Information", "Sports Information Group, LLC"),
    (r"Sporttrade", "Sporttrade Iowa LLC"),
    (r"Tipico", "Tipico Iowa, LLC"),
    (r"Twin\s+River", "Twin River Management Group, Inc."),
]
NUM = re.compile(r"\(?\$[\d,]+\.\d\d\)?")
OP_LINES = {"INTERNET HANDLE": "handle", "INTERNET NET RECEIPTS": "ggr"}


def _money(tok):
    v = float(tok.strip("()$").replace(",", ""))
    return -v if tok.startswith("(") else v


def parse_operators(part, period, url):
    """Rows from the BY OPERATOR blocks of one month's section."""
    i = part.find("BY OPERATOR")
    if i < 0:
        return []
    rows, header, data = [], [], {}

    def flush():
        if not data:
            return
        found = []
        for ln in header:
            for pat, name in ENTITIES:
                for m in re.finditer(pat, ln):
                    if name not in [n for _, n in found]:
                        found.append((m.start(), name))
        found.sort()
        n = len(next(iter(data.values())))
        if len(found) != n:
            print(f"  IA {period}: operator header not recognised ({len(found)} names, {n} columns) - block skipped")
            return
        for lab, vals in data.items():
            for (_, name), v in zip(found, vals):
                rows.append(Row(STATE, period, "osb", OP_LINES[lab], v, url, operator=name,
                                label=f"{lab.title()} (Online Sports Wagering by Operator)"))

    for line in part[i:].splitlines()[1:]:
        m = re.match(r"\s*(INTERNET (?:NET RECEIPTS|HANDLE|PAYOUTS))\s", line)
        if m:
            if m.group(1) in OP_LINES:
                data[m.group(1)] = [_money(t) for t in NUM.findall(line)]
            continue
        if not line.strip():
            continue
        if "REPORT" in line:
            break
        if data:
            flush()
            header, data = [], {}
        header.append(line)
    flush()
    return rows


def scrape():
    rows = {}
    for u in _report_links():
        body = fetch(u, max_age_days=7)
        for r in parse(pdf_text(body), u):
            rows[(r.period, r.product, r.operator, r.metric)] = r  # monthly file wins over FY file
    return list(rows.values())
