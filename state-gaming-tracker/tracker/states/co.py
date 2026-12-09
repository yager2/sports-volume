"""Colorado - secondary source. The Colorado Division of Gaming's site refuses automated downloads, so monthly
statewide handle and gross revenue (online + retail combined) come from Covers.com's
revenue tracker, labelled SECONDARY. See tracker/secondary.py."""
from ..secondary import rows_for

STATE = "CO"


def scrape():
    return rows_for(STATE, "Colorado", "Colorado Division of Gaming")
