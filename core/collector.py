from datetime import datetime, timezone

from database.db import init_db, set_source_status, upsert_deal
from scrapers import (
    aviasales_tj,
    fly4free,
    samokatus,
    secretflying,
    theflightdeal,
    travel_dealz,
    urlaubsguru,
    urlaubspiraten,
    urlaubstracker,
)

SCRAPERS = {
    "Urlaubspiraten": urlaubspiraten,
    "Urlaubsguru": urlaubsguru,
    "Travel-Dealz": travel_dealz,
    "Urlaubstracker": urlaubstracker,
    "SecretFlying": secretflying,
    "Fly4free": fly4free,
    "TheFlightDeal": theflightdeal,
    "Samokatus": samokatus,
    "Aviasales.tj": aviasales_tj,
}


def collect_all() -> dict:
    """Run every scraper, store new deals, refresh checked_at for existing
    ones, and record each source's status (Connected / No new deals / Error)
    so a broken source is never silently reported as working. One broken
    source never stops the others."""
    init_db()
    now = datetime.now(timezone.utc).isoformat()
    stats = {}

    for name, scraper in SCRAPERS.items():
        try:
            deals = scraper.fetch()
        except Exception as exc:
            set_source_status(name, "Error", str(exc), 0, 0, now)
            stats[name] = f"ошибка: {exc}"
            continue

        if not deals:
            set_source_status(name, "Error", "0 предложений получено — сайт мог измениться или временно недоступен", 0, 0, now)
            stats[name] = "0 получено"
            continue

        new_count = sum(1 for deal in deals if upsert_deal(deal))
        status = "Connected" if new_count > 0 else "No new deals"
        set_source_status(name, status, "", len(deals), new_count, now)
        stats[name] = f"{len(deals)} получено, {new_count} новых"

    return stats
