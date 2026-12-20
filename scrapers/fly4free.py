from scrapers.base import fetch_rss

SOURCE = "Fly4free"


def fetch():
    return fetch_rss(
        url="https://www.fly4free.com/feed/",
        source=SOURCE,
        category="Дешёвые авиабилеты",
    )
