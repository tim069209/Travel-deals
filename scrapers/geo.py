import re

# Keywords that ARE themselves a country/region name (not a city).
COUNTRY_NAMES = {
    "deutschland": "Германия", "germany": "Германия",
    "österreich": "Австрия", "austria": "Австрия",
    "schweiz": "Швейцария", "switzerland": "Швейцария",
    "spanien": "Испания", "spain": "Испания",
    "frankreich": "Франция", "france": "Франция",
    "italien": "Италия", "italy": "Италия",
    "portugal": "Португалия",
    "griechenland": "Греция", "greece": "Греция",
    "türkei": "Турция", "turkey": "Турция",
    "ägypten": "Египет", "egypt": "Египет",
    "kroatien": "Хорватия", "croatia": "Хорватия",
    "united kingdom": "Великобритания",
    "niederlande": "Нидерланды", "netherlands": "Нидерланды",
    "polen": "Польша", "poland": "Польша",
    "tschechien": "Чехия", "czechia": "Чехия", "czech republic": "Чехия",
    "schweden": "Швеция", "sweden": "Швеция",
    "norwegen": "Норвегия", "norway": "Норвегия",
    "dänemark": "Дания", "denmark": "Дания",
    "iceland": "Исландия",
    "irland": "Ирландия", "ireland": "Ирландия",
    "belgien": "Бельгия", "belgium": "Бельгия",
    "united states": "США", "usa": "США",
    "kanada": "Канада", "canada": "Канада",
    "mexiko": "Мексика", "mexico": "Мексика",
    "brasilien": "Бразилия", "brazil": "Бразилия",
    "australien": "Австралия", "australia": "Австралия",
    "neuseeland": "Новая Зеландия", "new zealand": "Новая Зеландия",
    "china": "Китай",
    "japan": "Япония",
    "südkorea": "Южная Корея", "south korea": "Южная Корея",
    "thailand": "Таиланд",
    "vietnam": "Вьетнам",
    "kambodscha": "Камбоджа", "cambodia": "Камбоджа",
    "sri lanka": "Шри-Ланка",
    "malediven": "Мальдивы", "maldives": "Мальдивы",
    "indien": "Индия", "india": "Индия",
    "namibia": "Намибия",
    "südafrika": "ЮАР", "south africa": "ЮАР",
    "kenia": "Кения", "kenya": "Кения",
    "sansibar": "Танзания", "zanzibar": "Танзания", "tansania": "Танзания", "tanzania": "Танзания",
    "dominikanische republik": "Доминикана", "dominican republic": "Доминикана",
    "panama": "Панама",
    "barbados": "Барбадос",
    "malaysia": "Малайзия",
    "turkmenistan": "Туркменистан",
}

# Keywords that are a city/airport, mapped to the country they're in.
CITY_TO_COUNTRY = {
    "frankfurt": "Германия", "berlin": "Германия", "hamburg": "Германия", "münchen": "Германия",
    "munich": "Германия", "köln": "Германия", "cologne": "Германия", "düsseldorf": "Германия",
    "stuttgart": "Германия", "hannover": "Германия",

    "wien": "Австрия", "vienna": "Австрия",

    "zürich": "Швейцария", "zurich": "Швейцария",

    "mallorca": "Испания", "lanzarote": "Испания", "gran canaria": "Испания", "kanaren": "Испания",
    "canary islands": "Испания", "madrid": "Испания", "barcelona": "Испания",

    "paris": "Франция",

    "venedig": "Италия", "venice": "Италия", "apulien": "Италия", "gardasee": "Италия",
    "südtirol": "Италия", "naples": "Италия", "neapel": "Италия",

    "lissabon": "Португалия", "lisbon": "Португалия", "porto": "Португалия",

    "santorini": "Греция", "kreta": "Греция", "crete": "Греция", "griechischen": "Греция",

    "zadar": "Хорватия",

    "london": "Великобритания", "manchester": "Великобритания",

    "amsterdam": "Нидерланды",

    "warsaw": "Польша", "warschau": "Польша", "kraków": "Польша", "krakow": "Польша",

    "prague": "Чехия", "prag": "Чехия",

    "göteborg": "Швеция", "gothenburg": "Швеция",

    "oslo": "Норвегия", "bergen": "Норвегия",

    "dublin": "Ирландия",

    "brussels": "Бельгия", "brüssel": "Бельгия",

    "new york": "США", "san francisco": "США", "los angeles": "США", "phoenix": "США",
    "philadelphia": "США", "seattle": "США", "dallas": "США", "chicago": "США", "miami": "США",
    "boston": "США", "washington": "США", "portland": "США", "orlando": "США",
    "anchorage": "США", "alaska": "США", "florida": "США",

    "toronto": "Канада",

    "baja california": "Мексика",

    "recife": "Бразилия",

    "sydney": "Австралия",

    "auckland": "Новая Зеландия",

    "shanghai": "Китай",

    "seoul": "Южная Корея", "busan": "Южная Корея",

    "bangkok": "Таиланд",

    "phnom penh": "Камбоджа",

    "colombo": "Шри-Ланка",

    "mumbai": "Индия",

    "mombasa": "Кения",

    "santiago de los caballeros": "Доминикана",

    "kuala lumpur": "Малайзия",
}

_ALL_KEYWORDS = {**CITY_TO_COUNTRY, **COUNTRY_NAMES}
_KEYWORD_PATTERNS = [
    (re.compile(r"\b" + re.escape(keyword) + r"\b", re.IGNORECASE), country)
    for keyword, country in _ALL_KEYWORDS.items()
]

_FILLER_WORDS = {
    "exotic", "tropical", "beautiful", "amazing", "stunning", "picturesque",
    "wonderful", "several", "many", "various", "charming", "idyllic",
}


def _strip_filler(text: str) -> str:
    words = [w for w in text.split() if w.strip(",.!").lower() not in _FILLER_WORDS]
    return " ".join(words).strip()


def guess_country(text: str) -> str:
    """Best-effort country guess from a short location string. Returns ''
    when nothing matches confidently — never invents a country."""
    if not text:
        return ""
    for pattern, country in _KEYWORD_PATTERNS:
        if pattern.search(text):
            return country
    return ""


def split_city_country(raw: str):
    """Best-effort split of a location phrase into (city, country).
    Returns ("", country) when raw is just a bare country name, (city, country)
    when a city and its country are both identified, or (city, "") when the
    country can't be confidently determined. Never invents either."""
    if not raw:
        return "", ""

    if "," in raw:
        city_part, country_part = raw.split(",", 1)
        city = _strip_filler(city_part).strip()
        country = guess_country(country_part) or guess_country(raw)
        return city, country

    stripped = _strip_filler(raw).strip()
    if stripped.lower() in COUNTRY_NAMES:
        return "", COUNTRY_NAMES[stripped.lower()]
    return stripped, guess_country(stripped)
