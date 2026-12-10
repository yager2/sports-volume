"""Kentucky - secondary source. The Kentucky Horse Racing and Gaming Corp. publishes only a
Tableau dashboard with downloads switched off, so monthly statewide ONLINE handle and gross
revenue come from Covers.com's revenue tracker, labelled SECONDARY. See tracker/secondary.py.

Covers' figures are online + retail combined up to August 2025 and online only from September
2025 (see secondary.ONLINE_FROM). Check: Oct 2026 Covers handle $325,070,381 = the dashboard's
online Grand Total $325,070,382; Aug 2025 Covers handle $193.1M = online $187.5M + retail $5.5M."""
from ..secondary import rows_for

STATE = "KY"


def scrape():
    return rows_for(STATE, "Kentucky", "Kentucky Horse Racing and Gaming Corp.")
