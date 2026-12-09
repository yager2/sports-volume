"""Maine - secondary source. The Maine Gambling Control Unit's site refuses automated downloads, so monthly
statewide handle and gross revenue (online + retail combined) come from Covers.com's
revenue tracker, labelled SECONDARY. See tracker/secondary.py."""
from ..secondary import rows_for

STATE = "ME"


def scrape():
    return rows_for(STATE, "Maine", "Maine Gambling Control Unit")
