import re

from scrapers.base import extract_price, fetch_html, make_deal

# RSS is blocked (401) and disallowed by robots.txt (Disallow: /feed/).
# /last-minute/ is a normal, robots-allowed page, and — unlike most of the
# site's search-driven pages — renders real offer cards with real prices in
# plain server-side HTML, so it can be parsed without running JavaScript.
URL = "https://www.urlaubsguru.de/last-minute/"
SOURCE = "Urlaubsguru"
CATEGORY = "Last Minute"

_PRICE_RE = re.compile(r"\d[\d.,]*\s?€")


def _extract_card(article):
    offer_link = article.find("a", href=re.compile(r"buchen\.urlaubsguru\.de/offer"))
    if not offer_link or not offer_link.get("href"):
        return None

    hotel_tag = article.find("p", id=re.compile(r"^offer-card-"))
    hotel_name = hotel_tag.get_text(strip=True) if hotel_tag else ""

    trip_type_tag = article.find("p", attrs={"aria-label": re.compile(r"^Reisetyp:")})
    trip_type = trip_type_tag.get_text(strip=True) if trip_type_tag else ""

    description_tag = article.find("p", attrs={"aria-label": re.compile(r"^Beschreibung:")})
    description = description_tag.get_text(strip=True) if description_tag else ""

    destination = ""
    for p in article.find_all("p"):
        if p.has_attr("aria-label"):
            continue
        text = p.get_text(strip=True)
        if "," in text and not re.search(r"\d", text):
            destination = text
            break

    price_text = ""
    for span in article.find_all("span"):
        text = span.get_text(strip=True)
        if _PRICE_RE.search(text):
            price_text = text
            break

    title = ": ".join(part for part in (trip_type, hotel_name) if part)
    if not title:
        return None

    return {
        "title": title,
        "url": offer_link["href"],
        "destination": destination,
        "price_text": price_text,
        "details": description,
    }


def fetch(limit: int = 30):
    soup = fetch_html(URL)
    deals = []
    seen_urls = set()

    for article in soup.find_all("article"):
        card = _extract_card(article)
        if not card or card["url"] in seen_urls:
            continue
        seen_urls.add(card["url"])

        price, currency = extract_price(card["price_text"])
        deals.append(
            make_deal(
                title=card["title"],
                url=card["url"],
                source=SOURCE,
                category=CATEGORY,
                price=price,
                currency=currency,
                destination=card["destination"],
                details=card["details"],
                # live search results have no publish date — leave it blank
                # rather than inventing one.
                published_at="",
            )
        )
        if len(deals) >= limit:
            break

    return deals
