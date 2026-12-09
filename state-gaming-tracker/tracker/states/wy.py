"""Wyoming - Gaming Commission. Online sports wagering by operator, from the
monthly "Combined Wagering Activity Report" PDFs (hosted on Google Drive).

Pages (link text "Month YYYY" -> Drive file):
  current year: https://gaming.wyo.gov/revenue-reports/financial-reports/combined-wagering-activity-reports
  archives:     .../historical-revenue-reports/archive-combined-wagering-activity-<yyyy>
                .../historical-revenue-reports/archive-combined-wagering-activity-reports-<yyyy>
                .../historical-revenue-reports/osw   (online sports only, 2021-2023)
"ONLINE SPORTS WAGERING" section, per operator:
  Monthly Wagers -> handle, Gross Gaming Revenue -> ggr (wagers - cash payouts),
  Taxable Gaming Revenue -> ngr, Tax Due (10%) -> tax,
  promo = DERIVED: Gross Gaming Revenue - Taxable Gaming Revenue.
2024 reports list operators as rows; 2025+ as columns. Both are read.
"""
import re
import subprocess
from datetime import date
from html import unescape

from ..common import Row, START_PERIOD, fetch, month_from_text

STATE = "WY"
BASE = "https://gaming.wyo.gov/revenue-reports"
PAGES = [BASE + "/financial-reports/combined-wagering-activity-reports",
         BASE + "/historical-revenue-reports/osw"]
ARCHIVE = BASE + "/historical-revenue-reports"
DL = "https://drive.usercontent.google.com/download?id={}&export=download"
MONEY = r"\$\s*(\(?[\d,]+\.\d{2}\)?|-)(?=\s|$)"
METRICS = {"monthly wagers": "handle", "gross gaming revenue": "ggr",
           "taxable gaming revenue": "ngr", "tax due": "tax"}


def _val(s):
    if s.strip() == "-":
        return 0.0
    v = float(s.strip("()").replace(",", ""))
    return -v if s.startswith("(") else v


def _drive_links(html):
    out = []
    for href, text in re.findall(r'<a [^>]*href="(https://drive\.google\.com/file/d/[^"]+)"[^>]*>(.*?)</a>', html, re.S):
        t = unescape(re.sub(r"<[^>]+>", "", text)).strip()
        p = month_from_text(t) if re.fullmatch(r"[A-Za-z]+ \d{4}", t) else None
        if p:
            out.append((p, re.search(r"/d/([^/]+)", href).group(1)))
    return out


def parse(text, period, url):
    i = text.find("ONLINE SPORTS WAGERING")
    if i < 0:
        return []
    block = []
    for line in text[i:].splitlines()[1:]:
        if re.match(r"\s*[A-Z][A-Z &]{6,}$", line) and "ONLINE" not in line:
            break  # next section header (e.g. WAGERING SUMMARY)
        block.append(line)
    data = {}  # (operator, metric) -> value
    header = None      # operator names, when operators are columns
    cols = None        # metric per value column, when operators are rows
    for line in block:
        vals = re.findall(MONEY, line)
        label = re.split(r"\$", line)[0].strip()
        if not vals:
            if "Operator" in line:
                heads = re.split(r"\s{2,}", line.strip())[1:]
                cols = [next((m for lab, m in METRICS.items() if h.lower().startswith(lab)), None) for h in heads]
                if len(cols) == 6 and cols[3] is None:  # early-2024 wrapped header: fixed order
                    cols = ["handle", None, None, "ggr", "ngr", "tax"]
                for k, h in enumerate(heads):         # "Taxable Gaming" wrapped above "Revenue"
                    if h.lower() == "revenue" and cols[k] is None:
                        cols[k] = "ngr" if "ggr" in cols else "ggr"
            elif re.search(r"[A-Za-z]", line) and "Revenue" not in line and "Payouts" not in line:
                header = re.split(r"\s{2,}", line.strip())
            continue
        key = next((m for lab, m in METRICS.items() if label.lower().startswith(lab)), None)
        if key and header and len(header) == len(vals):          # operators as columns
            for op, v in zip(header, vals):
                data[(op, key)] = _val(v)
        elif not key and "payout" not in label.lower() and cols and len(vals) == len(cols):  # operators as rows
            for k, v in zip(cols, vals):
                if k:
                    data[(label, k)] = _val(v)
    for m in ("handle", "ggr", "ngr", "tax"):   # a Total row split across pages: sum operators
        ops = [v for (o, mm), v in data.items() if mm == m and o.lower() != "total"]
        if ops and not any(o.lower() == "total" and mm == m for o, mm in data):
            data[("Total", m)] = round(sum(ops), 2)
    rows = []
    for (op, m), v in data.items():
        op_name = "TOTAL" if op.lower() == "total" else op
        lab = {"handle": "Monthly Wagers", "ggr": "Gross Gaming Revenue",
               "ngr": "Taxable Gaming Revenue", "tax": "Tax Due (10%)"}[m]
        rows.append(Row(STATE, period, "osb", m, v, url, operator=op_name, label=lab))
    for op in {o for o, _ in data}:
        if (op, "ggr") in data and (op, "ngr") in data:
            rows.append(Row(STATE, period, "osb", "promo", data[(op, "ggr")] - data[(op, "ngr")], url,
                            operator="TOTAL" if op.lower() == "total" else op,
                            label="DERIVED: Gross Gaming Revenue - Taxable Gaming Revenue"))
    return rows


def _text(pdf):
    return subprocess.run(["pdftotext", "-layout", "-", "-"], input=pdf, capture_output=True).stdout.decode()


def scrape():
    pages = list(PAGES)
    arch = fetch(ARCHIVE, max_age_days=7, binary=False)
    pages += sorted({ARCHIVE + "/" + h.rsplit("/", 1)[1] for h in
                     re.findall(r'href="(/revenue-reports/historical-revenue-reports/archive-combined-wagering[^"]+)"', arch)})
    files = {}
    for pg in pages:
        try:
            html = fetch(pg, max_age_days=1, binary=False)
        except Exception:
            continue
        for p, fid in _drive_links(html):
            files.setdefault(p, fid)
    newest = max(files) if files else ""
    rows = []
    for p, fid in sorted(files.items()):
        if p < START_PERIOD:
            continue
        url = DL.format(fid)
        pdf = fetch(url, max_age_days=1 if p >= newest[:4] else None)
        rows += parse(_text(pdf), p, f"https://drive.google.com/file/d/{fid}/view")
    return rows
