"""Secondary source for states whose regulator sites refuse automated downloads.

Covers.com publishes a monthly handle / gross revenue table for every state, compiled
from the regulators' reports:
  https://www.covers.com/betting/betting-revenue-tracker   (robots.txt allows it)
Its figures are online + retail COMBINED. Checked against the official figures this
tracker downloads (Oct 2025 - Sep 2026, 17 states): median gap within about +/-5%, exact
for MI, OR and WY; GGR definitions differ by state (e.g. before or after promos).
Every row is labelled "SECONDARY:" so the workbook and dashboard can flag it.
"""
import html
import re

from .common import Row, START_PERIOD, fetch

URL = "https://www.covers.com/betting/betting-revenue-tracker"
MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug",
                                   "sep", "oct", "nov", "dec"], 1)}
_cache = {}


def _num(v):
    if not re.search(r"\d", v):
        return None
    v = v.replace("(", "-")
    return float(re.sub(r"[^\d.\-]", "", v))


def tables():
    """{state name: {period: (handle, gross revenue)}} from the Covers page."""
    if "t" in _cache:
        return _cache["t"]
    s = fetch(URL, max_age_days=1, binary=False)
    out = {}
    for m in re.finditer(r"<h[1-4][^>]*>(.*?)</h[1-4]>\s*(?:(?!<h[1-4]).)*?(<table.*?</table>)", s, re.S):
        h = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
        mm = re.match(r"(.+?) (\d{4}) monthly data$", h)
        if not mm:
            continue
        name, y = mm.group(1), int(mm.group(2))
        for r in re.findall(r"<tr.*?</tr>", m.group(2), re.S)[1:]:
            c = [html.unescape(re.sub(r"<[^>]+>", "", x)).strip()
                 for x in re.findall(r"<t[hd][^>]*>.*?</t[hd]>", r, re.S)]
            if len(c) < 3 or c[0][:3].lower() not in MON:
                continue
            out.setdefault(name, {})[f"{y}-{MON[c[0][:3].lower()]:02d}"] = (_num(c[1]), _num(c[2]))
    _cache["t"] = out
    return out


def rows_for(state, name, regulator):
    """Statewide sb_total handle + ggr rows for one state, labelled SECONDARY."""
    data = tables().get(name)
    if not data:
        raise RuntimeError(f"{name} not found on {URL}")
    rows = []
    for p, (h, g) in sorted(data.items()):
        if p < START_PERIOD:
            continue
        for metric, v in (("handle", h), ("ggr", g)):
            if v is not None:
                rows.append(Row(state, p, "sb_total", metric, v, URL,
                                label=f"SECONDARY: Covers.com betting revenue tracker, compiled from {regulator} "
                                      f"reports; online + retail combined. The regulator's site refuses automated downloads."))
    return rows
