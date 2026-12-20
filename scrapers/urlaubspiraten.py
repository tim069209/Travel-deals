from scrapers.base import fetch_rss

SOURCE = "Urlaubspiraten"


def fetch():
    return fetch_rss(
        url="https://www.urlaubspiraten.de/feed/",
        source=SOURCE,
        category="Отели и отдых",
        # titles here are mostly emoji headlines with no price — the real
        # price/route is in the article summary
        search_summary=True,
    )
