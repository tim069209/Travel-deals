"""Builds Skyscanner/Aviasales search links (no API keys available — see
app.py's Meet & Travel section). Never invents a price or flight; it only
constructs a URL that opens the real site's own search for that route."""

import re

# A modest set of airports for cities that actually show up in Travel Deals
# data. When a city isn't here, we fall back to a plain route-name search —
# never guess a code.
CITY_TO_IATA = {
    "франкфурт": "FRA", "frankfurt": "FRA",
    "берлин": "BER", "berlin": "BER",
    "гамбург": "HAM", "hamburg": "HAM",
    "мюнхен": "MUC", "münchen": "MUC", "munich": "MUC",
    "кёльн": "CGN", "köln": "CGN", "cologne": "CGN",
    "дюссельдорф": "DUS", "düsseldorf": "DUS",
    "штутгарт": "STR", "stuttgart": "STR",
    "ганновер": "HAJ", "hannover": "HAJ",
    "вена": "VIE", "wien": "VIE", "vienna": "VIE",
    "цюрих": "ZRH", "zürich": "ZRH", "zurich": "ZRH",
    "мадрид": "MAD", "madrid": "MAD",
    "барселона": "BCN", "barcelona": "BCN",
    "малага": "AGP", "malaga": "AGP",
    "севилья": "SVQ", "sevilla": "SVQ",
    "пальма-де-мальорка": "PMI", "mallorca": "PMI",
    "париж": "CDG", "paris": "CDG",
    "венеция": "VCE", "venedig": "VCE", "venice": "VCE",
    "неаполь": "NAP", "naples": "NAP",
    "милан": "MXP", "milan": "MXP",
    "лиссабон": "LIS", "lissabon": "LIS", "lisbon": "LIS",
    "порту": "OPO", "porto": "OPO",
    "лондон": "LON", "london": "LON",
    "манчестер": "MAN", "manchester": "MAN",
    "дублин": "DUB", "dublin": "DUB",
    "амстердам": "AMS", "amsterdam": "AMS",
    "брюссель": "BRU", "brussels": "BRU",
    "варшава": "WAW", "warsaw": "WAW", "warschau": "WAW",
    "краков": "KRK", "kraków": "KRK", "krakow": "KRK",
    "гданьск": "GDN", "gdansk": "GDN",
    "прага": "PRG", "prague": "PRG", "prag": "PRG",
    "будапешт": "BUD", "budapest": "BUD",
    "стамбул": "IST", "istanbul": "IST",
    "анталья": "AYT", "antalya": "AYT",
    "каир": "CAI", "cairo": "CAI",
    "шарм-эш-шейх": "SSH", "sharm el sheikh": "SSH",
    "дубай": "DXB", "dubai": "DXB",
    "абу-даби": "AUH", "abu dhabi": "AUH",
    "эр-рияд": "RUH", "riyadh": "RUH",
    "джидда": "JED", "jeddah": "JED",
    "куала-лумпур": "KUL", "kuala lumpur": "KUL",
    "бангкок": "BKK", "bangkok": "BKK",
    "нью-йорк": "NYC", "new york": "NYC",
    "сан-франциско": "SFO", "san francisco": "SFO",
    "лос-анджелес": "LAX", "los angeles": "LAX",
    "торонто": "YTO", "toronto": "YTO",
    "москва": "MOW", "moscow": "MOW",
    "санкт-петербург": "LED", "saint petersburg": "LED",
    "екатеринбург": "SVX", "yekaterinburg": "SVX",
    "новосибирск": "OVB", "novosibirsk": "OVB",
    "казань": "KZN", "kazan": "KZN",
    "ижевск": "IJK", "izhevsk": "IJK",
    "владивосток": "VVO", "vladivostok": "VVO",
    "душанбе": "DYU", "dushanbe": "DYU",
    "худжанд": "LBD", "khujand": "LBD",
    "куляб": "TJU", "kulob": "TJU",
    "бохтар": "KQT",
    "ташкент": "TAS", "tashkent": "TAS",
    "самарканд": "SKD", "samarkand": "SKD",
    "андижан": "AZN", "andijan": "AZN",
    "алматы": "ALA", "almaty": "ALA",
    "астана": "NQZ", "astana": "NQZ",
    "ереван": "EVN", "yerevan": "EVN",
    "исламабад": "ISB", "islamabad": "ISB",
    "карачи": "KHI", "karachi": "KHI",
    "лахор": "LHE", "lahore": "LHE",
}


_FLIGHT_INCLUDED_HINTS = (
    "mit flug", "inkl. flug", "inklusive flug", "mit hin- und rückflug",
    "include flight", "including flight", "flights included", "mit flügen",
)
_FLIGHT_EXCLUDED_HINTS = (
    "ohne flug", "without flight", "nur hotel", "hotel only", "excl. flug",
)


def flight_included(deal: dict):
    """Best-effort guess at whether the deal's own price already covers a
    flight for its original finder. Returns True/False only when the title or
    description says so explicitly; None ("not stated") otherwise — a
    package's inclusions should never be assumed."""
    if deal.get("category") == "Дешёвые авиабилеты":
        return True
    text = f"{deal.get('title', '')} {deal.get('details', '')}".lower()
    if any(hint in text for hint in _FLIGHT_EXCLUDED_HINTS):
        return False
    if any(hint in text for hint in _FLIGHT_INCLUDED_HINTS):
        return True
    return None


def get_iata(city: str) -> str:
    """Looks up a known airport code for a city. Returns '' when the city
    isn't in our small table — never guesses a code."""
    if not city:
        return ""
    return CITY_TO_IATA.get(city.strip().lower(), "")


def build_search_links(origin_city: str, destination_city: str, depart_date=None, return_date=None):
    """Returns {"skyscanner": url, "aviasales": url, "resolved": bool}.
    When both cities resolve to a known airport, the links go straight to
    that route (with dates, if given). Otherwise both links fall back to the
    service's own homepage so the user can search by city name themselves —
    we never fabricate a route or a code we're not sure of."""
    origin_code = get_iata(origin_city)
    dest_code = get_iata(destination_city)

    if not (origin_code and dest_code):
        return {
            "skyscanner": "https://www.skyscanner.net/",
            "aviasales": "https://www.aviasales.com/",
            "resolved": False,
        }

    if depart_date:
        sky_depart = depart_date.strftime("%y%m%d")
        avia_depart = depart_date.strftime("%d%m")
    else:
        sky_depart = ""
        avia_depart = ""

    sky_url = f"https://www.skyscanner.net/transport/flights/{origin_code}/{dest_code}/"
    if sky_depart:
        sky_url += f"{sky_depart}/"
        if return_date:
            sky_url += f"{return_date.strftime('%y%m%d')}/"
    sky_url += "?adultsv2=1&cabinclass=economy"

    avia_code = f"{origin_code}{avia_depart}{dest_code}"
    if return_date and avia_depart:
        avia_code += return_date.strftime("%d%m")
    avia_code += "1"
    avia_url = f"https://www.aviasales.com/search/{avia_code}"

    return {"skyscanner": sky_url, "aviasales": avia_url, "resolved": True}
