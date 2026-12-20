import re

from scrapers.base import extract_price, fetch_html, make_deal
from scrapers.geo import country_from_iso

# robots.txt allows "/" and doesn't disallow this path. The site's own
# flight-deals table — real server-rendered prices, flag icons give an exact
# ISO country code for each city, so routes never need text-based guessing.
URL = "https://samokatus.ru/best-deals"
SOURCE = "Samokatus"
CATEGORY = "Дешёвые авиабилеты"

_FLAG_RE = re.compile(r"/flags/([a-z]{2})\.svg")
_TRIP_TYPE_RE = re.compile(r"\s*\b(RT|OW)\b\s*$")
_DASH_SPLIT_RE = re.compile(r"\s*[—–-]\s*")


def _flag_country(img_tag):
    if not img_tag or not img_tag.get("src"):
        return ""
    match = _FLAG_RE.search(img_tag["src"])
    return country_from_iso(match.group(1)) if match else ""


def fetch(limit: int = 40):
    soup = fetch_html(URL)
    deals = []
    seen_urls = set()

    for row in soup.select("table tr"):
        cells = row.find_all("td")
        if len(cells) < 2:
            continue

        route_div = cells[0].select_one("div.font-semibold")
        offer_link = cells[1].find("a", href=True)
        if not route_div or not offer_link:
            continue

        flags = route_div.find_all("img")
        if len(flags) < 2:
            continue
        origin_country = _flag_country(flags[0])
        destination_country = _flag_country(flags[1])

        route_text = _TRIP_TYPE_RE.sub("", route_div.get_text(" ", strip=True))
        parts = _DASH_SPLIT_RE.split(route_text, maxsplit=1)
        if len(parts) != 2:
            continue
        origin_city, destination_city = parts[0].strip(), parts[1].strip()

        price, currency = extract_price(offer_link.get_text(" ", strip=True))
        if price is None:
            continue

        href = offer_link["href"]
        if href in seen_urls:
            continue
        seen_urls.add(href)

        travel_dates = cells[3].get_text(strip=True) if len(cells) > 3 else ""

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
                origin_country=origin_country,
                destination_country=destination_country,
                travel_dates=travel_dates,
            )
        )
        if len(deals) >= limit:
            break

    return deals
