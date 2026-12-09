"""Massachusetts - Gaming Commission (MGC). One monthly revenue report PDF.

Page:    https://massgaming.com/regulations/revenue/  (latest month)
Archive: https://massgaming.com/regulations/revenue/revenue-report-archives/
Each report has a RETAIL LICENSEE table (Category 1 casinos, taxed 15%) and
an ONLINE LICENSEE table (Category 3 apps, taxed 20%). Columns:
  Current & Future Wagers Settled | Accrual Win | Hold % | Taxable Gaming Revenue | Tax
Wagers settled -> handle, accrual win -> ggr, taxable -> ngr (win less the
0.25% federal excise tax; MA does NOT let operators deduct promos), tax.
"""
import re

from ..common import Row, START_PERIOD, fetch, links, month_from_text, pdf_text

STATE = "MA"
PAGES = ["https://massgaming.com/regulations/revenue/",
         "https://massgaming.com/regulations/revenue/revenue-report-archives/"]
NUM = r"\$?\(?-?[\d,]+(?:\.\d+)?\)?|N/A"


def _num(s):
    if s == "N/A":
        return None
    neg = s.startswith("(") or "-" in s
    v = float(re.sub(r"[^\d.]", "", s))
    return -v if neg else v


def _table(lines, header):
    """Rows of (name, [handle, win, taxable, tax]) under a '<header>' line."""
    out, on = [], False
    for ln in lines:
        if re.match(rf"\s*{header}\s", ln):
            on = True
            continue
        if not on:
            continue
        if re.match(r"\s*Total\b", ln):
            break
        m = re.match(r"\s*([A-Za-z][A-Za-z .&'’-]+?)\s{2,}(.*)$", ln) or \
            re.match(r"\s*([A-Za-z][A-Za-z .&'’-]+?)\s+(\$.*)$", ln)
        if not m:
            continue
        toks = re.findall(r"[\d.]+%|" + NUM, m.group(2))
        vals = [t for t in toks if not t.endswith("%")]
        if len(vals) != 4:
            continue
        out.append((m.group(1).strip(), [_num(v) for v in vals]))
    return out


def parse(text, url):
    m = re.search(r"([A-Z][a-zA-Z]+ \d{4}) Revenue Report", text, re.I) or \
        re.search(r"([A-Z]+ \d{4}) REVENUE REPORT", text)
    period = month_from_text(m.group(1)) if m else None
    if not period or period < START_PERIOD:
        return []
    lines = text.splitlines()
    rows = []
    for prod, header, rate in (("retail_sb", "RETAIL LICENSEE", "15%"), ("osb", "ONLINE LICENSEE", "20%")):
        tab = _table(lines, header)
        if not tab:
            continue
        tot = [0.0] * 4
        for name, v in tab:
            for k, (metric, lab) in enumerate((("handle", "Current & Future Wagers Settled"),
                                               ("ggr", "Accrual Win"),
                                               ("ngr", "Taxable Gaming Revenue (win less federal excise; promos not deductible)"),
                                               ("tax", f"Tax Collected ({rate})"))):
                if v[k] is None:
                    continue
                tot[k] += v[k]
                rows.append(Row(STATE, period, prod, metric, v[k], url, operator=name, label=lab))
        for k, metric in enumerate(("handle", "ggr", "ngr", "tax")):
            rows.append(Row(STATE, period, prod, metric, tot[k], url,
                            label=f"Sum of {header.lower()}s"))
    return rows


def scrape():
    urls = []
    for p in PAGES:
        html = fetch(p, max_age_days=1, binary=False)
        urls += [u for u in links(html, r"/wp-content/uploads/[^\"]*Rev(enue)?-Report[^/]*\.pdf$", p)
                 if not re.search(r"Cat\.|Sports-Wagering|DFS|RHDF|^Revenue-", u.rsplit("/", 1)[-1])]
    out = {}
    for i, u in enumerate(dict.fromkeys(urls)):
        try:
            text = pdf_text(fetch(u, max_age_days=1 if i < 2 else None))
        except FileNotFoundError:
            continue
        for r in parse(text, u):
            out[(r.period, r.product, r.operator, r.metric)] = r
    return list(out.values())
