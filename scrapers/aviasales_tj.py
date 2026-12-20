import re

from scrapers.base import extract_price, fetch_html, make_deal

# robots.txt disallows /search, /click, /booking etc. but not the homepage —
# its route cards are real server-rendered content, not a JS search result.
URL = "https://www.aviasales.tj/"
SOURCE = "Aviasales.tj"
CATEGORY = "Дешёвые авиабилеты"

_DASH_SPLIT_RE = re.compile(r"\s*[—–-]\s*")


def fetch(limit: int = 40):
    soup = fetch_html(URL)
    deals = []
    seen_urls = set()

    for link in soup.find_all("a", href=re.compile(r"^/routes/")):
        spans = link.find_all("span")
        if len(spans) < 2:
            continue

        route_text = spans[0].get_text(" ", strip=True)
        price_text = spans[1].get_text(" ", strip=True)

        parts = _DASH_SPLIT_RE.split(route_text, maxsplit=1)
        if len(parts) != 2:
            continue
        origin_city, destination_city = parts[0].strip(), parts[1].strip()

        price, currency = extract_price(price_text)
        if price is None:
            continue

        href = "https://www.aviasales.tj" + link["href"]
        if href in seen_urls:
            continue
        seen_urls.add(href)

        deals.append(
            make_deal(
                title=f"{origin_city} → {destination_city}",
                url=href,
                source=SOURCE,
                category=CATEGORY,
                price=price,
                currency=currency,
                origin=origin_city,
                destination=destination_city,
                # no flag icons here (unlike samokatus) — country comes from
                # make_deal's own city/country dictionary lookup
            )
        )
        if len(deals) >= limit:
            break

    return deals
