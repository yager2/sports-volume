"""Arizona - secondary source. The Arizona Department of Gaming's site refuses automated downloads, so monthly
statewide handle and gross revenue (online + retail combined) come from Covers.com's
revenue tracker, labelled SECONDARY. See tracker/secondary.py."""
from ..secondary import rows_for

STATE = "AZ"


def scrape():
    return rows_for(STATE, "Arizona", "Arizona Department of Gaming")
