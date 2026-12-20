import re

from scrapers.base import extract_price, extract_route, fetch_html, make_deal

# RSS/sitemap return 403 (bot-blocked at the CDN level), but the homepage
# itself is a normal, robots-allowed WordPress blog listing with real post
# links and dates in plain server-side HTML.
URL = "https://www.secretflying.com/"
SOURCE = "SecretFlying"
CATEGORY = "Дешёвые авиабилеты"


def fetch(limit: int = 30):
    soup = fetch_html(URL)
    deals = []

    for article in soup.find_all("article"):
        # h3.entry-title holds two <a> tags: a hidden, textless affiliate
        # redirect first, then the real post link — select it explicitly.
        link_tag = article.select_one("h3.entry-title a.title-link") or article.select_one(
            "h3.entry-title a[href*='secretflying.com']"
        )
        if not link_tag or not link_tag.get("href"):
            continue

        title = link_tag.get_text(strip=True)
        url = link_tag["href"].strip()
        if not title or not url:
            continue

        date_tag = article.select_one("time.entry-date")
        published_at = date_tag.get_text(strip=True) if date_tag else ""

        price, currency = extract_price(title)
        origin, destination = extract_route(title)

        deals.append(
            make_deal(
                title=title,
                url=url,
                source=SOURCE,
                category=CATEGORY,
                price=price,
                currency=currency,
                origin=origin,
                destination=destination,
                published_at=published_at,
                fallback_text=title,
            )
        )
        if len(deals) >= limit:
            break

    return deals
