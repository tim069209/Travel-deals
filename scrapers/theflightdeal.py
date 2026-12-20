from scrapers.base import fetch_rss

SOURCE = "TheFlightDeal"


def fetch():
    return fetch_rss(
        url="https://www.theflightdeal.com/feed/",
        source=SOURCE,
        category="Дешёвые авиабилеты",
    )
