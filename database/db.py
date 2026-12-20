import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "deals.db"

# Approximate, fixed conversion rates used ONLY to put different currencies in
# a sane order when sorting/filtering by price. Displayed prices are never
# changed — this never invents or alters a shown price, just orders cards
# sensibly instead of comparing raw USD/EUR/GBP numbers as if they were equal.
APPROX_TO_EUR = {"EUR": 1.0, "USD": 0.92, "GBP": 1.17, "RUB": 0.0095, "TJS": 0.085}

SORT_LABELS = ["Сначала дешёвые", "Сначала дорогие", "Сначала новые"]


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(conn, table: str, column: str, coltype: str = "TEXT"):
    existing = [row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}")


def init_db():
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS deals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            price REAL,
            currency TEXT,
            destination TEXT,
            country TEXT,
            category TEXT,
            source TEXT,
            url TEXT UNIQUE NOT NULL,
            published_at TEXT,
            checked_at TEXT
        )
        """
    )
    # columns added after the original schema — migrate existing databases in place
    _ensure_column(conn, "deals", "origin")
    _ensure_column(conn, "deals", "origin_country")
    _ensure_column(conn, "deals", "destination_city")
    _ensure_column(conn, "deals", "details")
    _ensure_column(conn, "deals", "alt_sources")
    _ensure_column(conn, "deals", "travel_dates")

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS source_status (
            source TEXT PRIMARY KEY,
            status TEXT,
            message TEXT,
            found_count INTEGER,
            new_count INTEGER,
            checked_at TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def _find_cross_source_match(conn, deal: dict):
    """Looks for the same route+price already saved from a DIFFERENT source.
    Only merges on an exact match of origin city, destination city, price and
    currency — strict on purpose, to never merge two unrelated deals just
    because they happen to share a price."""
    if not (deal.get("origin") and deal.get("destination_city") and deal.get("price") is not None and deal.get("currency")):
        return None
    return conn.execute(
        """
        SELECT id, alt_sources FROM deals
        WHERE source != :source
          AND lower(origin) = lower(:origin)
          AND lower(destination_city) = lower(:destination_city)
          AND price = :price AND currency = :currency
        LIMIT 1
        """,
        deal,
    ).fetchone()


def upsert_deal(deal: dict) -> bool:
    """Insert a new deal, refresh checked_at if the url already exists, or —
    when the same route+price was already found from a different source —
    record this as an additional source on that existing row instead of
    creating a duplicate card. Returns True only for a genuinely new deal."""
    conn = get_connection()
    cur = conn.execute("SELECT id FROM deals WHERE url = ?", (deal["url"],))
    if cur.fetchone():
        conn.execute("UPDATE deals SET checked_at = :checked_at WHERE url = :url", deal)
        conn.commit()
        conn.close()
        return False

    match = _find_cross_source_match(conn, deal)
    if match:
        alt_sources = json.loads(match["alt_sources"]) if match["alt_sources"] else []
        if not any(a["url"] == deal["url"] for a in alt_sources):
            alt_sources.append({"source": deal["source"], "url": deal["url"]})
        conn.execute(
            "UPDATE deals SET alt_sources = ?, checked_at = ? WHERE id = ?",
            (json.dumps(alt_sources, ensure_ascii=False), deal["checked_at"], match["id"]),
        )
        conn.commit()
        conn.close()
        return False

    conn.execute(
        """
        INSERT INTO deals (
            title, price, currency, destination, destination_city, country,
            origin, origin_country, category, source, url, published_at,
            details, travel_dates, checked_at, alt_sources
        )
        VALUES (
            :title, :price, :currency, :destination, :destination_city, :country,
            :origin, :origin_country, :category, :source, :url, :published_at,
            :details, :travel_dates, :checked_at, '[]'
        )
        """,
        deal,
    )
    conn.commit()
    conn.close()
    return True


def _price_in_eur(price, currency):
    if price is None:
        return None
    return price * APPROX_TO_EUR.get(currency, 1.0)


def get_deals(
    min_price=None,
    max_price=None,
    category=None,
    source=None,
    country=None,
    origin_country=None,
    search=None,
    sort_by="Сначала дешёвые",
):
    conn = get_connection()
    query = "SELECT * FROM deals WHERE 1=1"
    params = {}

    if category:
        query += " AND category = :category"
        params["category"] = category
    if source:
        query += " AND source = :source"
        params["source"] = source
    if country:
        query += " AND country = :country"
        params["country"] = country
    if origin_country:
        query += " AND origin_country = :origin_country"
        params["origin_country"] = origin_country
    if search:
        query += " AND title LIKE :search"
        params["search"] = f"%{search}%"

    rows = [dict(r) for r in conn.execute(query, params).fetchall()]
    conn.close()

    for row in rows:
        row["price_eur"] = _price_in_eur(row["price"], row["currency"])
        row["alt_sources"] = json.loads(row["alt_sources"]) if row.get("alt_sources") else []

    # price filtering/sorting compares an approximate EUR value so EUR/USD/GBP
    # deals aren't mixed as if their raw numbers meant the same thing
    if min_price is not None:
        rows = [r for r in rows if r["price_eur"] is not None and r["price_eur"] >= min_price]
    if max_price is not None:
        rows = [r for r in rows if r["price_eur"] is not None and r["price_eur"] <= max_price]

    if sort_by == "Сначала новые":
        rows.sort(key=lambda r: r["checked_at"] or "", reverse=True)
    elif sort_by == "Сначала дорогие":
        rows.sort(key=lambda r: (r["price_eur"] is None, -(r["price_eur"] or 0)))
    else:
        rows.sort(key=lambda r: (r["price_eur"] is None, r["price_eur"] or 0))

    return rows


def get_filter_options():
    conn = get_connection()

    def distinct(column):
        return [r[0] for r in conn.execute(
            f"SELECT DISTINCT {column} FROM deals WHERE {column} IS NOT NULL AND {column} != '' ORDER BY {column}"
        ).fetchall()]

    options = {
        "categories": distinct("category"),
        "sources": distinct("source"),
        "countries": distinct("country"),
        "origin_countries": distinct("origin_country"),
    }
    conn.close()
    return options


def get_last_update():
    conn = get_connection()
    row = conn.execute("SELECT MAX(checked_at) FROM deals").fetchone()
    conn.close()
    return row[0] if row else None


def count_deals():
    conn = get_connection()
    row = conn.execute("SELECT COUNT(*) FROM deals").fetchone()
    conn.close()
    return row[0] if row else 0


def set_source_status(source, status, message, found_count, new_count, checked_at):
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO source_status (source, status, message, found_count, new_count, checked_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(source) DO UPDATE SET
            status = excluded.status,
            message = excluded.message,
            found_count = excluded.found_count,
            new_count = excluded.new_count,
            checked_at = excluded.checked_at
        """,
        (source, status, message, found_count, new_count, checked_at),
    )
    conn.commit()
    conn.close()


def get_source_statuses():
    conn = get_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM source_status ORDER BY source").fetchall()]
    conn.close()
    return rows
