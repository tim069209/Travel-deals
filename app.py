import html
from datetime import datetime

import streamlit as st

import meet_travel
from core.collector import collect_all
from core.scheduler import start_scheduler
from database.db import (
    SORT_LABELS,
    count_deals,
    get_deals,
    get_filter_options,
    get_last_update,
    get_source_statuses,
    init_db,
)

STATUS_ICONS = {"Connected": "🟢", "No new deals": "🟡", "Error": "🔴"}

st.set_page_config(page_title="Travel Deals", page_icon="✈️", layout="wide")

CARD_CSS = """
<style>
.deal-card {
    background: #ffffff;
    border: 1px solid #e6e6e6;
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 14px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04);
}
.deal-price {
    font-size: 1.6rem;
    font-weight: 700;
    color: #0a7d3c;
}
.deal-title {
    font-size: 1.05rem;
    font-weight: 600;
    margin-bottom: 6px;
}
.deal-meta {
    color: #6b6b6b;
    font-size: 0.85rem;
    margin-top: 4px;
}
.deal-badge {
    display: inline-block;
    background: #f0f4ff;
    color: #2b4fcf;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 0.75rem;
    margin-right: 6px;
}
</style>
"""
st.markdown(CARD_CSS, unsafe_allow_html=True)


@st.cache_resource
def _ensure_background_updates():
    init_db()
    return start_scheduler(interval_minutes=60)


_ensure_background_updates()

if st.session_state.get("view") == "meet_travel" and st.session_state.get("selected_deal"):
    meet_travel.render(st.session_state["selected_deal"])
    st.stop()

st.title("✈️ Travel Deals")
st.caption("Агрегатор туристических скидок — одна лента вместо десяти сайтов")

with st.sidebar:
    st.header("Фильтры")

    options = get_filter_options()

    search = st.text_input("Поиск по названию", "")
    category = st.selectbox("Категория", ["Все"] + options["categories"])
    source = st.selectbox("Источник", ["Все"] + options["sources"])
    country = st.selectbox("Страна назначения", ["Все"] + options["countries"])
    origin_country = st.selectbox("Страна отправления", ["Все"] + options["origin_countries"])

    col_min, col_max = st.columns(2)
    with col_min:
        price_min = st.number_input("Цена от", min_value=0, value=0, step=50)
    with col_max:
        price_max = st.number_input("Цена до", min_value=0, value=0, step=50)

    sort_by = st.selectbox("Сортировка", SORT_LABELS)

    st.divider()
    if st.button("🔄 Обновить сейчас", use_container_width=True):
        with st.spinner("Собираем предложения с источников..."):
            stats = collect_all()
        st.success("Готово!")
        for name, result in stats.items():
            st.caption(f"{name}: {result}")

last_update = get_last_update()
total = count_deals()

if last_update:
    try:
        dt = datetime.fromisoformat(last_update)
        last_update_str = dt.strftime("%d.%m.%Y %H:%M UTC")
    except ValueError:
        last_update_str = last_update
    st.caption(f"Последнее обновление: {last_update_str} · предложений в базе: {total}")
else:
    st.info("База пуста. Нажмите «Обновить сейчас» в боковой панели, чтобы собрать первые предложения.")

with st.expander("Статус источников", expanded=False):
    statuses = get_source_statuses()
    if not statuses:
        st.caption("Источники ещё не проверялись.")
    else:
        for s in statuses:
            icon = STATUS_ICONS.get(s["status"], "⚪")
            try:
                checked_str = datetime.fromisoformat(s["checked_at"]).strftime("%d.%m %H:%M UTC")
            except (ValueError, TypeError):
                checked_str = s["checked_at"] or "—"
            line = f"{icon} **{s['source']}** — {s['status']} · найдено {s['found_count']}, новых {s['new_count']} · проверено {checked_str}"
            if s["message"]:
                line += f" · _{s['message']}_"
            st.markdown(line)

deals = get_deals(
    min_price=price_min if price_min > 0 else None,
    max_price=price_max if price_max > 0 else None,
    category=None if category == "Все" else category,
    source=None if source == "Все" else source,
    country=None if country == "Все" else country,
    origin_country=None if origin_country == "Все" else origin_country,
    search=search.strip() if search.strip() else None,
    sort_by=sort_by,
)

if not deals:
    st.warning("Пока нет предложений по заданным фильтрам.")
else:
    for deal in deals:
        price_str = f"{deal['price']:.0f} {deal['currency'] or ''}".strip() if deal["price"] else "цена не указана"

        destination_label = deal["destination_city"] or deal["destination"] or deal["country"]
        route_parts = [p for p in (deal["origin"], destination_label) if p]
        route = " → ".join(route_parts)
        countries = " / ".join(c for c in (deal["origin_country"], deal["country"]) if c)
        published = deal["published_at"] or ""
        travel_dates = deal.get("travel_dates") or ""

        meta_bits = [b for b in (route or countries, travel_dates, published) if b]
        meta = " · ".join(html.escape(b) for b in meta_bits)

        details_html = f'<div class="deal-meta">{html.escape(deal["details"])}</div>' if deal.get("details") else ""

        alt_sources = deal.get("alt_sources") or []
        alt_html = ""
        if alt_sources:
            names = ", ".join(html.escape(a["source"]) for a in alt_sources)
            alt_html = f'<div class="deal-meta">Также найдено на: {names}</div>'

        st.markdown(
            f"""
            <div class="deal-card">
                <span class="deal-badge">{html.escape(deal['source'] or '')}</span>
                <span class="deal-badge">{html.escape(deal['category'] or '')}</span>
                <div class="deal-title">{html.escape(deal['title'])}</div>
                <div class="deal-price">{html.escape(price_str)}</div>
                <div class="deal-meta">{meta}</div>
                {details_html}
                {alt_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
        btn_col1, btn_col2 = st.columns([1, 1.3])
        btn_col1.link_button("Открыть предложение →", deal["url"])
        if btn_col2.button("🤝 Путешествовать вместе", key=f"meet_{deal['id']}"):
            st.session_state.view = "meet_travel"
            st.session_state.selected_deal = deal
            st.session_state.participants = []
            st.rerun()
