"""Kentucky - secondary source. The Kentucky Horse Racing and Gaming Corp.'s site refuses automated downloads, so monthly
statewide handle and gross revenue (online + retail combined) come from Covers.com's
revenue tracker, labelled SECONDARY. See tracker/secondary.py."""
from ..secondary import rows_for

STATE = "KY"


def scrape():
    return rows_for(STATE, "Kentucky", "Kentucky Horse Racing and Gaming Corp.")
