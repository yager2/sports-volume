"""Mississippi - Gaming Commission (MGC). Sports betting is retail only
(at casinos, including on-property mobile). One monthly Sports Wagering
Report, by region, with a statewide line.

Page: https://www.msgamingcommission.com/reports/monthly_reports
Files: https://www.msgamingcommission.com/files/monthly_reports/MMYY_sports_wagering.xlsx
       (or .pdf when no Excel copy was posted)
"Overall for State": Write -> handle, Taxable Revenue -> ggr (retail_sb).
"""
import io
import re
from datetime import date

import openpyxl

from ..common import Row, START_PERIOD, fetch, pdf_text

STATE = "MS"
BASE = "https://www.msgamingcommission.com/files/monthly_reports/{mmyy}_sports_wagering.{ext}"


def _state_line_xlsx(body):
    wb = openpyxl.load_workbook(io.BytesIO(body), data_only=True, read_only=True)
    for ws in wb.worksheets:
        for r in ws.iter_rows(values_only=True):
            c = [x for x in r if x is not None]
            if c and isinstance(c[0], str) and c[0].strip().lower().startswith("overall for state"):
                nums = [x for x in c[1:] if isinstance(x, (int, float))]
                if len(nums) >= 2:
                    return nums[0], nums[1]
    return None


def _state_line_pdf(body):
    t = pdf_text(body)
    m = re.search(r"Overall for State\s+\$?\s*([\d,]+\.\d\d)\s+\$?\s*(\(?-?[\d,]+\.\d\d\)?)", t)
    if not m:
        return None
    g = m.group(2)
    gv = float(re.sub(r"[^\d.]", "", g))
    return float(m.group(1).replace(",", "")), (-gv if g.startswith("(") or "-" in g else gv)


def scrape():
    rows = []
    y, mo = int(START_PERIOD[:4]), int(START_PERIOD[5:])
    today = date.today()
    while (y, mo) < (today.year, today.month):
        period = f"{y}-{mo:02d}"
        mmyy = f"{mo:02d}{y % 100:02d}"
        recent = (today.year * 12 + today.month) - (y * 12 + mo) <= 3
        got = None
        for ext, reader in (("xlsx", _state_line_xlsx), ("pdf", _state_line_pdf)):
            url = BASE.format(mmyy=mmyy, ext=ext)
            try:
                body = fetch(url, max_age_days=1 if recent else None)
            except Exception:
                continue
            magic = b"PK" if ext == "xlsx" else b"%PDF"
            if not body.startswith(magic):
                continue  # the site answers a missing file with an HTML page
            try:
                got = reader(body)
            except Exception:
                got = None
            if got:
                break
        if got:
            h, g = got
            rows.append(Row(STATE, period, "retail_sb", "handle", h, url, label="Write (Overall for State)"))
            rows.append(Row(STATE, period, "retail_sb", "ggr", g, url, label="Taxable Revenue (Overall for State)"))
        mo += 1
        if mo > 12:
            y, mo = y + 1, 1
    return rows
