from scrapers.base import fetch_rss

SOURCE = "Urlaubstracker"


def fetch():
    return fetch_rss(
        url="https://www.urlaubstracker.de/feed/",
        source=SOURCE,
        category="Last Minute",
    )
