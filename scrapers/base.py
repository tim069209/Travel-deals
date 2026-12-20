import calendar
import re
from datetime import datetime, timezone

import feedparser
import httpx
from bs4 import BeautifulSoup

from scrapers.geo import guess_country, split_city_country

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; TravelDealsBot/1.0)"}

# Route patterns only match a full "origin -> destination" structure, never a
# single-sided "von X" / "nach X" fragment — German idioms like "Hotel nach
# Wahl" ("hotel of your choice") would otherwise be misread as a destination.
ROUTE_PATTERNS = [
    re.compile(
        r"\bvon\s+([^\d€$£\n]{2,30}?)\s+nach\s+((?:(?!\s+nach\s+)[^\d€$£\n]){2,45}?)\s*(?:ab|für)?\s*[\d€$£]",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bfrom\s+([^\d€$£\n]{2,30}?)\s+to\s+((?:(?!\s+to\s+)[^\d€$£\n]){2,45}?)\s*(?:for|from)?\s*[\d€$£]",
        re.IGNORECASE,
    ),
]

# "Airline: City A – City B." — common in theflightdeal / secretflying style titles
COLON_DASH_PATTERN = re.compile(
    r":\s*([A-Za-zÀ-ÿ][\w\sÀ-ÿ\.]{1,30}?)\s*[–-]\s*([A-Za-zÀ-ÿ][\w\sÀ-ÿ,\.\(\)]{1,60}?)\."
)

JUNK_SUFFIX = re.compile(r"[^\w)]+$")


def _clean_location(raw: str) -> str:
    return JUNK_SUFFIX.sub("", raw.strip()).strip()


def extract_route(title: str):
    """Best-effort origin/destination extraction from a deal title.
    Returns ("", "") when no clear route is stated — never invents one."""
    for pattern in ROUTE_PATTERNS:
        match = pattern.search(title)
        if match:
            origin, destination = _clean_location(match.group(1)), _clean_location(match.group(2))
            if origin and destination:
                return origin, destination

    match = COLON_DASH_PATTERN.search(title)
    if match:
        origin, destination = _clean_location(match.group(1)), _clean_location(match.group(2))
        if origin and destination:
            return origin, destination

    return "", ""


#  /  are the non-breaking spaces Russian-locale sites use as a
# thousands separator (e.g. "6\xa0060 ₽") — plain ASCII space is deliberately
# excluded so the number can't accidentally swallow surrounding words.
_NUM = r"\d[\d.,  ]*"

PRICE_PATTERNS = [
    (re.compile(r"€\s?(" + _NUM + r")"), "EUR"),
    (re.compile(r"(" + _NUM + r")\s?€"), "EUR"),
    (re.compile(r"\$\s?(" + _NUM + r")"), "USD"),
    (re.compile(r"£\s?(" + _NUM + r")"), "GBP"),
    (re.compile(r"₽\s?(" + _NUM + r")"), "RUB"),
    (re.compile(r"(" + _NUM + r")\s?₽"), "RUB"),
    (re.compile(r"(" + _NUM + r")\s?TJS", re.IGNORECASE), "TJS"),
]


def _parse_number(raw: str):
    raw = raw.strip().replace(" ", "").replace(" ", "")
    if "," in raw and "." in raw:
        # e.g. "1.234,56" -> dot is thousands separator, comma is decimal
        raw = raw.replace(".", "").replace(",", ".")
    elif "," in raw:
        raw = raw.replace(",", ".")
    elif "." in raw:
        # lone dot: "1.099" is thousands (German), "19.99" is decimal
        last_group = raw.split(".")[-1]
        if len(last_group) == 3:
            raw = raw.replace(".", "")
    try:
        return float(raw)
    except ValueError:
        return None


def extract_price(text: str):
    """Best-effort price/currency extraction from a title. Returns (None, None)
    if nothing can be confidently parsed — never invent a price."""
    if not text:
        return None, None
    for pattern, currency in PRICE_PATTERNS:
        match = pattern.search(text)
        if match:
            price = _parse_number(match.group(1))
            if price is not None:
                return price, currency
    return None, None


CATEGORY_KEYWORDS = [
    ("error fare", "Error Fares"),
    ("flash sale", "Flash Sales"),
    ("price drop", "Price Drops"),
    ("last minute", "Last Minute"),
    ("last-minute", "Last Minute"),
]


def detect_category(title: str, default: str) -> str:
    """Overrides the source's default category when the title itself clearly
    signals one of the standard deal categories."""
    lowered = title.lower()
    for keyword, category in CATEGORY_KEYWORDS:
        if keyword in lowered:
            return category
    return default


def _clean_summary(raw_html: str, limit: int = 220) -> str:
    if not raw_html:
        return ""
    text = BeautifulSoup(raw_html, "html.parser").get_text(" ", strip=True)
    return text[:limit].strip()


def _normalize_date(entry) -> str:
    """Feeds use different date formats; feedparser already parses most of
    them into a struct_time, so normalize to ISO 8601 UTC when possible."""
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        try:
            return datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc).isoformat()
        except (OverflowError, ValueError):
            pass
    return entry.get("published", "") or entry.get("updated", "")


# A one-sided "von X" / "from X" mention (no matching "nach"/"to") usually
# names a DEPARTURE point, e.g. "Business Class von Frankfurt ab 1.198€" or
# "Kreuzfahrt ab Savona". Guessing a country straight from such a title risks
# reporting the origin as if it were the destination, so the title-only
# fallback below is skipped whenever this shows up.
_ORIGIN_MARKER = re.compile(r"\b(von|from)\b", re.IGNORECASE)


def make_deal(
    title,
    url,
    source,
    category,
    price=None,
    currency=None,
    origin="",
    destination="",
    published_at="",
    details="",
    fallback_text="",
    travel_dates="",
    origin_country=None,
    destination_country=None,
):
    """Assemble a deal dict with consistent derived fields (route split into
    city/country, category auto-detection). Shared by every scraper so the
    schema stays in one place.

    fallback_text: when no explicit route was found, many titles still name a
    real country directly (e.g. "Urlaub auf Kreta") without "nach"/"to" — if
    that text contains a recognized country name, use it for the destination
    country. Never invents a city, only recognizes a country already named.

    origin_country / destination_country: pass these when a scraper already
    knows the country for certain (e.g. from a flag icon's ISO code) instead
    of leaving it to the text-based keyword guess."""
    destination_city, guessed_destination_country = split_city_country(destination)
    if destination_country is None:
        destination_country = guessed_destination_country
        if not destination_country and fallback_text and not _ORIGIN_MARKER.search(fallback_text):
            destination_country = guess_country(fallback_text)
    if origin_country is None:
        origin_country = guess_country(origin)
    return {
        "title": title,
        "price": price,
        "currency": currency,
        "destination": destination,
        "destination_city": destination_city,
        "country": destination_country,
        "origin": origin,
        "origin_country": origin_country,
        "category": detect_category(title, category),
        "source": source,
        "url": url,
        "published_at": published_at,
        "details": details,
        "travel_dates": travel_dates,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


def fetch_rss(url: str, source: str, category: str, limit: int = 30, search_summary: bool = False):
    """Fetch and parse an RSS/Atom feed into a list of deal dicts. Raises on
    HTTP/network errors so the collector can report *why* a source failed —
    it does not swallow errors, since one broken source is already isolated
    by the collector's own per-source try/except.

    search_summary: when a site's titles don't carry the price/route (e.g.
    Urlaubspiraten's emoji headlines), opt in to also searching the full
    article summary. Left off by default — sites that mix in non-deal posts
    (credit-card news, loyalty-program updates) can have an unrelated number
    in the body mistaken for a price, so only enable this where it's needed."""
    response = httpx.get(url, headers=HEADERS, timeout=15, follow_redirects=True)
    response.raise_for_status()

    feed = feedparser.parse(response.content)
    deals = []

    for entry in feed.entries[:limit]:
        title = entry.get("title", "").strip()
        link = entry.get("link", "").strip()
        if not title or not link:
            continue

        raw_summary = entry.get("summary", "")
        details = _clean_summary(raw_summary, limit=220)

        if search_summary:
            full_summary = _clean_summary(raw_summary, limit=2000)
            search_text = f"{title} {full_summary}"
        else:
            search_text = title

        price, currency = extract_price(search_text)
        origin, destination = extract_route(search_text)
        published = _normalize_date(entry)

        deals.append(
            make_deal(
                title=title,
                url=link,
                source=source,
                category=category,
                price=price,
                currency=currency,
                origin=origin,
                destination=destination,
                published_at=published,
                details=details,
                # title only, not the full summary — body prose too often
                # names an unrelated place in passing (departure airport,
                # a comparison, etc.) and would misattribute the country
                fallback_text=title,
            )
        )

    return deals


def fetch_html(url: str) -> BeautifulSoup:
    """Fetch a page and parse it with BeautifulSoup. Raises on HTTP/network
    errors, same contract as fetch_rss."""
    response = httpx.get(url, headers=HEADERS, timeout=15, follow_redirects=True)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")
