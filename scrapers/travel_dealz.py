from scrapers.base import fetch_rss

SOURCE = "Travel-Dealz"

# Recurring editorial columns, not individual deals — they round up several
# unrelated routes/news items, so tagging them with a single country would be
# misleading rather than merely incomplete.
_NON_DEAL_PREFIXES = ("die woche im travel-dealz forum", "was war los bei travel-dealz")


def fetch():
    deals = fetch_rss(
        url="https://travel-dealz.de/feed/",
        source=SOURCE,
        category="Дешёвые путешествия",
    )
    return [d for d in deals if not d["title"].lower().startswith(_NON_DEAL_PREFIXES)]
