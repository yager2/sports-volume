"""West Virginia - WV Lottery Commission. Sports wagering (online + retail
combined) and interactive gaming (iGaming).

The Lottery's own site (wvlottery.com) only shows weekly figures in a
JavaScript app with no downloadable files. The source used here is the
Lottery's monthly unaudited financial statements, which state law requires it
to file with the Legislature ("Monthly Report on Lottery Operations"):
  listing: https://www.wvlegislature.gov/Reports/Agency_Reports/agencylist_all.cfm
  files:   https://www.wvlegislature.gov/legisdocs/reports/agency/L04_FY_<fy>_<id>.pdf

Read from each statement's notes:
  NOTE 10 - SPORTS WAGERING: "adjusted gross wagering receipts for the month
    ... were $X" -> sb_total ggr (online+retail; no split, no handle).
    "Sports Wagering Privilege Tax" (10%, in $ thousands) -> sb_total tax.
  NOTE 11 - INTERACTIVE WAGERING: "adjusted gross interactive gaming receipts
    for the month ... were $X" -> igaming ngr (AGR is after promotional
    credits, capped by statute), "Interactive Wagering Privilege Tax" (15%)
    -> igaming tax.
No handle and no promo figures are published in these statements.
"""

import hashlib
import re
import subprocess
import tempfile
from pathlib import Path

from ..common import Row, fetch, month_from_text, pdf_text, START_PERIOD

STATE = "WV"
BASE = "https://www.wvlegislature.gov"
LISTING = BASE + "/Reports/Agency_Reports/agencylist_all.cfm"
# Statements no longer on the listing page (it shows the latest fiscal year).
EXTRA = [
    "/legisdocs/reports/agency/L04_FY_2025_26431.pdf",
    "/legisdocs/reports/agency/L04_FY_2025_26671.pdf",
    "/legisdocs/reports/agency/L04_FY_2025_26834.pdf",
]

MONEY = r"\$\s*([\d,][\d,\s]*?\d)\s*(?:,\s*)?(?:and|respectively)\b"


def _money(s):
    # the PDF text layer puts stray spaces inside numbers: "$2,95 1 ,36 1"
    # (OCR sometimes reads "$" as "§" or "S")
    digits = re.sub(r"[^\d]", "", s)
    return float(digits) if digits else None


def parse(text, url):
    t = re.sub(r"\s+", " ", text)
    m = re.search(r"for the month end(?:ing|ed) (\w+) \d[\d ]*, ?((?:\d ?){4})", t, re.I)
    period = month_from_text(f"{m.group(1)} {m.group(2).replace(' ', '')}") if m else None
    if not period:
        return []
    rows = []
    for pat, prod, metric, label in (
        (r"Sports Wagering adjusted gross wagering receipts for the month.*?were " + MONEY,
         "sb_total", "ggr", "Sports Wagering adjusted gross wagering receipts (online + retail)"),
        (r"Interactive Wagering adjusted gross interactive gaming receipts for the month.*?were " + MONEY,
         "igaming", "ngr", "Interactive Wagering adjusted gross interactive gaming receipts"),
    ):
        mm = re.search(pat, t, re.I)
        if mm:
            rows.append(Row(STATE, period, prod, metric, _money(mm.group(1)) or 0, url, label=label))
    for line in text.splitlines():
        for key, prod, label in (
            ("Sports Wagering Privilege Tax", "sb_total", "Sports Wagering Privilege Tax (10%)"),
            ("Interactive Wagering Privilege Tax", "igaming", "Interactive Wagering Privilege Tax (15%)"),
        ):
            if line.strip().startswith(key):
                cells = [c for c in re.split(r"\s{2,}|\$", line[line.index(key) + len(key):]) if c.strip()]
                if cells and not any(r.product == prod and r.metric == "tax" for r in rows):
                    rows.append(Row(STATE, period, prod, "tax", (_money(cells[0]) or 0) * 1000, url,
                                    label=label + ", current month, reported in $ thousands"))
    # OCR guard: AGR and tax are reported independently, and tax is a flat
    # rate of AGR (10% sports, 15% iGaming) - drop a pair that disagrees.
    out = [r for r in rows if r.value is not None]
    for prod, metric, rate in (("sb_total", "ggr", .10), ("igaming", "ngr", .15)):
        agr = next((r for r in out if r.product == prod and r.metric == metric), None)
        tax = next((r for r in out if r.product == prod and r.metric == "tax"), None)
        if agr and tax and abs(tax.value / (agr.value * rate) - 1) > 0.02:
            out = [r for r in out if r not in (agr, tax)]
    return out


def _text(body):
    """Text layer, or OCR (tesseract) for the statements filed as scans.
    OCR output is cached next to the download cache."""
    text = pdf_text(body)
    if len(text.strip()) > 500:
        return text
    cache = Path(__file__).resolve().parents[2] / ".cache" / ("wv_ocr_" + hashlib.sha1(body).hexdigest() + ".txt")
    if cache.exists():
        return cache.read_text()
    with tempfile.TemporaryDirectory() as d:
        Path(d, "f.pdf").write_bytes(body)
        subprocess.run(["pdftoppm", "-r", "200", "-gray", "-png", "f.pdf", "p"], cwd=d, check=True)
        out = []
        for png in sorted(Path(d).glob("p-*.png")):
            r = subprocess.run(["tesseract", str(png), "-", "--psm", "6"], capture_output=True, text=True)
            out.append(r.stdout)
    text = "\n".join(out)
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(text)
    return text


def scrape():
    html = fetch(LISTING, max_age_days=0.5, binary=False)
    urls = re.findall(r'Lottery Commission\s*</b></td>\s*<td[^>]*>([^<]*)</td>.*?href="([^"]+L04_[^"]+\.pdf)"',
                      html, re.S)
    paths = {p for title, p in urls if re.search(r"Monthly|Operations", title)} | set(EXTRA)
    rows = []
    for p in sorted(paths):
        try:
            body = fetch(BASE + p)
        except FileNotFoundError:
            continue
        rows += [r for r in parse(_text(body), BASE + p) if r.period >= START_PERIOD]
    return rows
