"""Montana - Montana Lottery, "Sports Bet Montana" (the state-run sportsbook:
terminals and an app usable at licensed bars/taverns). Weekly figures only.

Source: the Lottery's weekly news posts ("released sports wagering data for the
week ending <Month D>: Handle: $X Payout: $Y Gross Gaming Revenue: $Z"),
https://montanalottery.com/news/ , read through the site's public WordPress
posts API (category "Sports Bet Montana") because the news page loads older
posts with JavaScript.

Weeks are turned into calendar months with tracker.weekly.to_months (each week
split evenly by day; a partly covered month is scaled up and marked ESTIMATE).
Product: sb_total (one lottery-run product; no online/retail split published).
"""
import json
import re
from datetime import date, datetime, timedelta
from html import unescape

from ..common import Row, START_PERIOD, fetch
from ..weekly import to_months

STATE = "MT"
NEWS = "https://montanalottery.com/news/"
API = ("https://montanalottery.com/wp-json/wp/v2/posts?categories={cat}&per_page=100&page={page}"
       "&_fields=date,link,content")
MONEY = r"(\(?\$[\d,]+\)?)"
PAT = re.compile(r"Handle:?\s*" + MONEY + r".{0,60}?Payouts?:?\s*" + MONEY +
                 r".{0,80}?(?:Gross Gaming Revenue|GGR):?\s*" + MONEY, re.S)


def _v(s):
    v = float(re.sub(r"[^\d]", "", s))
    return -v if "(" in s else v


def _week_end(text, posted):
    m = re.search(r"week ending ([A-Z][a-z]+)\.? (\d{1,2})(?:, (\d{4}))?", text)
    if not m:  # no date in the post: the Saturday on or before the post date
        return posted - timedelta(days=(posted.weekday() - 5) % 7)
    mon = datetime.strptime(m.group(1)[:3], "%b").month
    y = int(m.group(3)) if m.group(3) else posted.year
    d = date(y, mon, int(m.group(2)))
    if d > posted:  # e.g. week ending Dec 30 announced on Jan 3
        d = date(y - 1, mon, int(m.group(2)))
    return d


def scrape():
    cats = json.loads(fetch("https://montanalottery.com/wp-json/wp/v2/categories?per_page=50", max_age_days=7))
    cat = next(c["id"] for c in cats if c["name"].lower().startswith("sports bet montana"))
    weeks, links = {}, {}
    page = 1
    while True:
        try:
            posts = json.loads(fetch(API.format(cat=cat, page=page), max_age_days=1))
        except Exception:
            break
        if not isinstance(posts, list) or not posts:
            break
        for p in posts:
            text = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", p["content"]["rendered"])))
            m = PAT.search(text)
            if not m:
                continue
            posted = date.fromisoformat(p["date"][:10])
            end = _week_end(text, posted)
            h, pay, ggr = (_v(x) for x in m.groups())
            weeks[end] = (7, {"handle": h, "ggr": ggr})
            links[end] = p["link"]
        if len(posts) < 100:
            break
        page += 1
    months = to_months([(e, d, v) for e, (d, v) in sorted(weeks.items())],
                       "Sports Bet Montana", "Montana Lottery weekly releases")
    rows = []
    for period, (vals, label, _) in months.items():
        if period < START_PERIOD:
            continue
        y, mo = map(int, period.split("-"))
        src = next((links[e] for e in sorted(links) if (e.year, e.month) == (y, mo)), NEWS)
        for metric, v in vals.items():
            rows.append(Row(STATE, period, "sb_total", metric, v, src, label=label))
            rows.append(Row(STATE, period, "sb_total", metric, v, src, operator="Sports Bet Montana",
                            label=label))
    return rows
