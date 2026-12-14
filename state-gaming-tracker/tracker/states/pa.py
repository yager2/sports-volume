"""Pennsylvania - Gaming Control Board (PGCB).

Revenue page (current fiscal year, Excel + PDF):
  https://gamingcontrolboard.pa.gov/news-and-transparency/revenue
Files used (one workbook per fiscal year, July-June, by casino licensee):
  FYxx-yy Monthly Sports Wagering Report Summary.xlsx
  FYxx-yy Monthly Interactive Gaming Report Summary.xlsx
Prior fiscal years stay online under /sites/default/files/<YYYY-MM>/ - the
folder is the upload month, so older years are found by probing the July-
September folders after the year closed.

Mapping
  OSB      handle = "Handle*", ggr = "Revenue", promo = "Promotional Credits",
           ngr = "Gross Revenue (Taxable)", tax = State Tax Due (34%) + LSA (2%)
  iGaming  handle = "Wagers Received" (slots + banking tables)
           ggr = slots "Gross Revenue" + tables "Gross Revenue" + poker
                 "Revenue (Rake & Tournament Fees)"
           promo = not reported. PA does NOT allow iGaming promo deductions,
                 so ngr == ggr.
           tax = state tax + CFA county grants + local share assessments
"""

import io
import re

import openpyxl

from ..common import (Row, fetch, links, month_from_text, num, START_PERIOD)

STATE = "PA"
BASE = "https://gamingcontrolboard.pa.gov"
INDEX = BASE + "/news-and-transparency/revenue"
KINDS = {"sw": "Monthly%20Sports%20Wagering%20Report%20Summary",
         "ig": "Monthly%20Interactive%20Gaming%20Report%20Summary"}


def _fy_label(start_year: int) -> str:
    return f"FY{start_year % 100:02d}-{(start_year + 1) % 100:02d}"


def _find_files() -> dict[tuple[str, int], str]:
    """{(kind, fy_start_year): url}"""
    found = {}
    html = fetch(INDEX, max_age_days=0.5, binary=False)
    # forgiving about how PGCB writes the name ("FY26-27 Monthly Sports Wagering Report Summary",
    # "FY 2026-2027 ...", underscores, "_0" suffixes ...)
    words = {"sw": ("sports", "wagering", "summary"), "ig": ("interactive", "gaming", "summary")}
    for u in links(html, r"\.xlsx$", BASE):
        name = re.sub(r"[^a-z0-9]+", " ", u.rsplit("/", 1)[-1].replace("%20", " ").lower())
        m = re.search(r"fy\s*(?:20)?(\d{2})\s*(?:20)?(\d{2})\b", name)
        if not m or "fantasy" in name:
            continue
        for kind, ws in words.items():
            if all(w in name.split() for w in ws):
                found.setdefault((kind, 2000 + int(m.group(1))), u)
    # Closed fiscal years: probe the folders they are re-uploaded to.
    first = int(START_PERIOD[:4]) - (1 if int(START_PERIOD[5:]) < 7 else 0)
    cur = max([fy for (_, fy) in found] or [first])
    for fy in range(first, cur):
        for kind, stem in KINDS.items():
            if (kind, fy) in found:
                continue
            for folder_month in ("07", "08", "09", "10", "06"):
                for suffix in ("", "_0", "%20", "_1"):
                    u = f"{BASE}/sites/default/files/{fy + 1}-{folder_month}/{_fy_label(fy)}%20{stem}{suffix}.xlsx"
                    try:
                        fetch(u)
                        found[(kind, fy)] = u
                        break
                    except Exception:
                        continue
                if (kind, fy) in found:
                    break
    return found


def _blocks(ws):
    """Yield (entity, section, label, {period: value}) from a PGCB summary sheet."""
    header = None
    entity = section = None
    for row in ws.iter_rows(values_only=True):
        cells = list(row)
        if header is None:
            ps = {i: month_from_text(c) for i, c in enumerate(cells) if isinstance(c, str) and month_from_text(c)}
            if len(ps) >= 6:
                header = ps
            continue
        nonempty = [(i, c) for i, c in enumerate(cells) if c not in (None, "")]
        if not nonempty:
            continue
        i0, first = nonempty[0]
        if len(nonempty) == 1 and isinstance(first, str):
            t = first.strip()
            low = t.lower()
            if any(k in low for k in ("sports wagering", "interactive slots", "interactive tables",
                                      "banking tables", "poker")):
                section = re.sub(r"\s*\d+$", "", t)
            else:
                entity, section = t, None
            continue
        if isinstance(first, str) and entity and section:
            vals = {header[i]: num(c) for i, c in nonempty[1:] if i in header}
            yield entity, section, first.strip(), vals


def _parse_sw(body: bytes, url: str) -> list[Row]:
    ws = openpyxl.load_workbook(io.BytesIO(body), data_only=True).worksheets[0]
    out = []
    sec_map = {"online sports wagering": "osb", "retail sports wagering": "retail_sb"}
    for entity, section, label, vals in _blocks(ws):
        product = sec_map.get(section.lower())
        if not product:
            continue
        low = label.lower()
        metric = ("handle" if low.startswith("handle") else
                  "ggr" if low == "revenue" else
                  "promo" if low.startswith("promotional") else
                  "ngr" if low.startswith("gross revenue") else
                  "tax" if ("tax" in low or "local share" in low) else None)
        if not metric:
            continue
        op = "TOTAL" if entity.upper().startswith("GRAND TOTAL") else entity.strip()
        for period, v in vals.items():
            if v is None or period < START_PERIOD:
                continue
            out.append(Row(STATE, period, product, metric, v, url, op, label))
    # retail has no separate Revenue/promo lines: taxable == revenue
    return _collapse(out)


def _parse_ig(body: bytes, url: str) -> list[Row]:
    ws = openpyxl.load_workbook(io.BytesIO(body), data_only=True).worksheets[0]
    out = []
    for entity, section, label, vals in _blocks(ws):
        s, low = section.lower(), label.lower()
        sub = ("igaming_slots" if "slots" in s else
               "igaming_poker" if "poker" in s else
               "igaming_tables" if "banking" in s else None)
        if not sub:
            continue
        metric = ("handle" if low.startswith("wagers") else
                  "ggr" if (low.startswith("gross revenue") or low.startswith("revenue")) else
                  "tax" if ("tax" in low or "local share" in low or "cfa" in low) else None)
        if not metric:
            continue
        op = "TOTAL" if entity.upper().startswith("GRAND TOTAL") else entity.strip()
        for period, v in vals.items():
            if v is None or period < START_PERIOD:
                continue
            out.append(Row(STATE, period, sub, metric, v, url, op, label))
    out = _collapse(out)
    # igaming total = slots + tables + poker; ngr == ggr (no promo deduction)
    tot = {}
    for r in out:
        if r.metric in ("handle", "ggr", "tax"):
            k = (r.period, r.operator, r.metric)
            tot[k] = tot.get(k, 0.0) + r.value
    for (p, op, met), v in tot.items():
        out.append(Row(STATE, p, "igaming", met, v, url, op, "sum of slots + tables + poker"))
        if met == "ggr":
            out.append(Row(STATE, p, "igaming", "ngr", v, url, op,
                           "Gross Revenue (PA allows no iGaming promo deduction, so NGR = GGR)"))
    return out


def _collapse(rows: list[Row]) -> list[Row]:
    """Sum rows sharing (period, product, operator, metric) - e.g. several tax
    lines -> one tax figure."""
    acc = {}
    for r in rows:
        k = (r.period, r.product, r.operator, r.metric)
        if k in acc:
            acc[k].value += r.value
            if r.label not in acc[k].label:
                acc[k].label += " + " + r.label
        else:
            acc[k] = Row(r.state, r.period, r.product, r.metric, r.value, r.source_url, r.operator, r.label)
    return list(acc.values())


def _drop_unreported(rows: list[Row]) -> list[Row]:
    """Future months in the current FY workbook are blank or 0 - drop any
    month whose statewide handle/ggr is 0."""
    live = {(r.period, r.product) for r in rows
            if r.operator == "TOTAL" and r.metric in ("handle", "ggr") and r.value}
    return [r for r in rows if (r.period, r.product) in live]


def scrape():
    rows = []
    files = _find_files()
    # fail loudly (not silently stale) if this fiscal year's workbooks can't be found; in
    # July the new year's file isn't posted yet, so only check from August on
    from datetime import date
    t = date.today()
    if t.month >= 8 or t.month <= 6:
        fy = t.year if t.month >= 8 else t.year - 1
        missing = [k for k in ("sw", "ig") if (k, fy) not in files]
        if missing:
            raise RuntimeError(f"PA: {_fy_label(fy)} workbook(s) {missing} not linked on {INDEX}")
    for (kind, fy), url in sorted(files.items()):
        if f"{fy + 1}-06" < START_PERIOD:
            continue
        body = fetch(url, max_age_days=0.5 if fy == max(f for _, f in files) else None)
        rows += _parse_sw(body, url) if kind == "sw" else _parse_ig(body, url)
    rows = _drop_unreported(rows)
    # retail rows: PGCB reports only taxable revenue -> also store as ggr
    rows += [Row(r.state, r.period, r.product, "ggr", r.value, r.source_url, r.operator,
                 r.label + " (retail: no promo line, revenue == taxable)")
             for r in rows if r.product == "retail_sb" and r.metric == "ngr"]
    return rows
