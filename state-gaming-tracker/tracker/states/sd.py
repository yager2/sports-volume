"""South Dakota - Commission on Gaming (Dept. of Revenue). Sports wagering is
retail only (Deadwood casinos; no statewide mobile), from the monthly gaming
statistics PDF.

Page: https://dor.sd.gov/businesses/gaming/#statistics  (links titled "<Month> <Year> ... Stats")
"Sports Wagering" totals line: casinos reporting, Handle, Statistical Win,
Avg. Payout %. Statistical Win -> ggr (handle - payouts), Handle -> handle.
Product: retail_sb.
"""
import hashlib
import os
import re
import subprocess
import tempfile
from html import unescape

from ..common import CACHE_DIR, Row, START_PERIOD, fetch, month_from_text

STATE = "SD"
PAGE = "https://dor.sd.gov/businesses/gaming/"


def parse(text, period, url):
    i = text.find("Sports Wagering")
    if i < 0:
        return []
    for line in text[i:i + 1500].splitlines():
        if line.strip().startswith("Totals"):
            vals = re.findall(r"\(?\$\s*[\d,]+\.\d{2}\)?", line)
            if len(vals) >= 2:
                h, w = (float(re.sub(r"[^\d.]", "", v)) * (-1 if "(" in v else 1) for v in vals[:2])
                pct = re.search(r"(-?[\d.]+)\s*%", line)
                if pct and h and abs((1 - w / h) * 100 - float(pct.group(1))) > 0.2:
                    return []  # numbers disagree with the printed payout % (likely an OCR misread)
                return [Row(STATE, period, "retail_sb", "handle", h, url, label="Sports Wagering Handle"),
                        Row(STATE, period, "retail_sb", "ggr", w, url,
                            label="Sports Wagering Statistical Win (handle - payouts)")]
    return []


def _text(pdf):
    """pdftotext; scanned (image-only) PDFs fall back to OCR, cached by file hash."""
    t = subprocess.run(["pdftotext", "-layout", "-", "-"], input=pdf, capture_output=True).stdout.decode()
    if len(t.strip()) > 50:
        return t
    cache = os.path.join(CACHE_DIR, "sd_ocr_" + hashlib.sha1(pdf).hexdigest() + ".txt")
    if os.path.exists(cache):
        return open(cache, encoding="utf-8").read()
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "f.pdf"), "wb").write(pdf)
        subprocess.run(["pdftoppm", "-r", "200", "-png", os.path.join(d, "f.pdf"), os.path.join(d, "p")], check=True)
        out = []
        for img in sorted(f for f in os.listdir(d) if f.endswith(".png")):
            out.append(subprocess.run(["tesseract", os.path.join(d, img), "-", "--psm", "6"],
                                      capture_output=True).stdout.decode())
    t = "\n".join(out)
    open(cache, "w", encoding="utf-8").write(t)
    return t


def scrape():
    html = fetch(PAGE, max_age_days=1, binary=False)
    files = {}
    for href, title in re.findall(r'href="(/media/[^"]+\.pdf)"[^>]*title="([^"]+)"', html):
        t = unescape(title)
        if "racing" in t.lower() or not re.search(r"(?i)stat", t):
            continue
        m = re.match(r"\s*([A-Za-z]+)\.? (\d{4})", t)
        p = month_from_text(f"{m.group(1)} {m.group(2)}") if m else None
        if p and p >= START_PERIOD:
            files.setdefault(p, "https://dor.sd.gov" + href)
    newest = max(files) if files else ""
    rows = []
    for p, url in sorted(files.items()):
        pdf = fetch(url, max_age_days=1 if p == newest else None)
        rows += parse(_text(pdf), p, url)
    return rows
