"""Meet & Travel: given a tour the user already picked from the main feed,
helps them find flights for other participants joining from other cities.

No flight-price API is available without keys (checked: Travelpayouts and
Skyscanner's partner API both return 401/require auth), so this never shows
an automatic flight price. It builds a Skyscanner/Aviasales search link
pre-filled with the route and date, and lets the user type in the price they
find there — the running total is built only from prices a person actually
confirmed, never guessed.
"""

import html
from datetime import date, timedelta

import streamlit as st

from core.flight_links import build_search_links, flight_included
from database.db import APPROX_TO_EUR

CURRENCIES = list(APPROX_TO_EUR.keys())


def _init_state():
    if "participants" not in st.session_state:
        st.session_state.participants = []
    if "participant_counter" not in st.session_state:
        st.session_state.participant_counter = 0


def render(deal: dict):
    _init_state()

    if st.button("← Назад к ленте"):
        st.session_state.view = "feed"
        st.session_state.participants = []
        st.rerun()

    st.title("🤝 Meet & Travel")
    st.caption("Находит авиабилеты для участников, которые присоединяются к этому туру из других городов")

    destination_label = deal.get("destination_city") or deal.get("destination") or deal.get("country") or "не указано"
    destination_country = deal.get("country") or ""
    country_suffix = f", {destination_country}" if destination_country and destination_country != destination_label else ""
    price_str = f"{deal['price']:.0f} {deal['currency']}" if deal.get("price") else "не указана"
    included = flight_included(deal)
    included_str = {True: "да, включён в цену", False: "нет, не включён", None: "источник не указал"}[included]

    st.markdown(
        f"""
        <div class="deal-card">
            <span class="deal-badge">{html.escape(deal.get('source') or '')}</span>
            <span class="deal-badge">{html.escape(deal.get('category') or '')}</span>
            <div class="deal-title">{html.escape(deal['title'])}</div>
            <div class="deal-price">{html.escape(price_str)}</div>
            <div class="deal-meta">Направление: {html.escape(destination_label + country_suffix)}</div>
            <div class="deal-meta">Даты поездки: {html.escape(deal.get('travel_dates') or 'не указаны источником')}</div>
            <div class="deal-meta">Перелёт для первого участника: {included_str}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()
    st.subheader("Участники")
    st.caption("Первый участник — тот, кто нашёл этот тур; его билет уже учтён в цене выше (если включён).")

    with st.form("add_participant", clear_on_submit=True):
        cols = st.columns([2, 2, 1.3])
        name = cols[0].text_input("Имя участника")
        departure_city = cols[1].text_input("Город отправления")
        accommodation_included = cols[2].checkbox("Жильё включено", value=True)
        if st.form_submit_button("+ Добавить участника") and departure_city.strip():
            st.session_state.participant_counter += 1
            st.session_state.participants.append(
                {
                    "id": st.session_state.participant_counter,
                    "name": name.strip() or f"Участник {st.session_state.participant_counter}",
                    "departure_city": departure_city.strip(),
                    "accommodation_included": accommodation_included,
                    "flight_price": None,
                    "flight_currency": "EUR",
                    "depart_date": date.today() + timedelta(days=30),
                }
            )

    if not st.session_state.participants:
        st.info("Добавьте первого участника, чтобы начать поиск авиабилетов.")

    base_rate = APPROX_TO_EUR.get(deal.get("currency"), 1.0)
    total_eur = (deal.get("price") or 0) * base_rate
    missing_prices = []
    no_accommodation = []
    to_remove = None

    for participant in st.session_state.participants:
        pid = participant["id"]
        with st.container(border=True):
            st.markdown(f"**{participant['name']}** — из города *{participant['departure_city']}*")

            c1, c2, c3 = st.columns([1.3, 1, 1])
            depart_date = c1.date_input("Дата вылета", value=participant["depart_date"], key=f"date_{pid}")
            participant["depart_date"] = depart_date

            links = build_search_links(participant["departure_city"], destination_label, depart_date)
            if not links["resolved"]:
                st.caption(
                    "⚠️ Город не распознан по коду аэропорта — ссылки откроют поиск на сайте, "
                    "введите города вручную там."
                )
            lcol1, lcol2 = st.columns(2)
            lcol1.link_button("🔎 Искать на Skyscanner", links["skyscanner"], use_container_width=True)
            lcol2.link_button("🔎 Искать на Aviasales", links["aviasales"], use_container_width=True)

            price_val = c2.number_input(
                "Цена билета (если нашли)", min_value=0.0, step=10.0,
                value=participant["flight_price"] or 0.0, key=f"price_{pid}",
            )
            currency_val = c3.selectbox(
                "Валюта", CURRENCIES, index=CURRENCIES.index(participant["flight_currency"]), key=f"cur_{pid}"
            )
            participant["flight_price"] = price_val if price_val > 0 else None
            participant["flight_currency"] = currency_val

            accommodation = st.checkbox(
                "Жильё включено", value=participant["accommodation_included"], key=f"acc_{pid}"
            )
            participant["accommodation_included"] = accommodation

            if participant["flight_price"]:
                total_eur += participant["flight_price"] * APPROX_TO_EUR.get(participant["flight_currency"], 1.0)
            else:
                missing_prices.append(participant["name"])
            if not accommodation:
                no_accommodation.append(participant["name"])

            if st.button("Удалить участника", key=f"remove_{pid}"):
                to_remove = pid

    if to_remove is not None:
        st.session_state.participants = [p for p in st.session_state.participants if p["id"] != to_remove]
        st.rerun()

    st.divider()
    st.subheader("Общая стоимость")
    st.markdown(f"### ≈ {total_eur:.0f} EUR (ориентировочно)")
    st.caption(
        "Включает цену тура" + (" (перелёт учтён)" if included else " (без перелёта первого участника — источник его не включает)")
        + " и только те билеты участников, цену которых вы подтвердили вручную."
    )
    if missing_prices:
        st.warning("Цена билета ещё не указана для: " + ", ".join(missing_prices) + ". Проверьте по ссылкам выше.")
    if no_accommodation:
        st.info("Жильё не включено для: " + ", ".join(no_accommodation) + " — им нужно будет забронировать его отдельно.")
    st.caption(
        "Публичный API Skyscanner/Aviasales без ключа недоступен (проверено: оба требуют авторизацию), "
        "поэтому цены на билеты участников не подбираются автоматически — откройте ссылку и впишите то, что увидите."
    )
