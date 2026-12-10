"""Kentucky - secondary source. The Kentucky Horse Racing and Gaming Corp. publishes only a
Tableau dashboard with downloads switched off, so monthly statewide ONLINE handle and gross
revenue come from Covers.com's revenue tracker, labelled SECONDARY. See tracker/secondary.py.

Covers' Kentucky figures are online only: for October 2026 its handle ($325,070,381) equals the
dashboard's online Grand Total ($325,070,382), and its GGR ($24.69M) equals online handle minus
winnings. Retail (about 2% of handle) is not included."""
from ..secondary import rows_for

STATE = "KY"


def scrape():
    return rows_for(STATE, "Kentucky", "Kentucky Horse Racing and Gaming Corp.", product="osb",
                    scope="online only (matches the KHRGC dashboard's online total, Oct 2026)")
