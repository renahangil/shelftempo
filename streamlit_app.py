"""Entry point for the ShelfTempo preview."""

import os
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

from shelftempo.comparison_ui import show_comparison
from shelftempo.i18n import LANGUAGES, day_label, tr
from shelftempo.serving import (
    DATABASE_URL_ENV,
    MAX_WINDOW_DAYS,
    Catalog,
    ServingUnavailable,
    load_catalog,
    load_window,
)
from shelftempo.simulation import DailyDemand


@st.cache_data(ttl=60, max_entries=1, show_spinner=False)
def load_remote_catalog():
    return load_catalog()


def select_history(catalog: Catalog) -> tuple[str, date, date] | None:
    products = {product.stock_code: product for product in catalog.products}
    previous_version, previous_sku, previous_dates = st.session_state.get(
        "history_selection", (catalog.version, None, ())
    )
    release_changed = previous_version != catalog.version
    sku_key = f"sku:{catalog.version}"
    if release_changed and previous_sku is not None:
        if previous_sku in products:
            st.session_state[sku_key] = previous_sku
        else:
            st.warning(
                tr(
                    "The selected product is unavailable in the new dataset. Choose another product."
                )
            )
    if not products:
        st.session_state.history_selection = (catalog.version, None, ())
        st.info(tr("No products with daily sales data are available."))
        return None

    stock_code = st.selectbox(
        "SKU",
        options=list(products),
        index=None,
        placeholder=tr("Choose a product"),
        format_func=lambda code: f"{code} · {products[code].label}",
        key=sku_key,
    )
    if stock_code is None:
        st.session_state.history_selection = (catalog.version, None, ())
        return None

    product = products[stock_code]
    initial_days = min(29, (product.last_day - product.first_day).days)
    initial_dates: tuple[date, ...] = (
        product.first_day,
        product.first_day + timedelta(days=initial_days),
    )
    if stock_code == previous_sku:
        initial_dates = previous_dates
        if release_changed and not (
            len(previous_dates) == 2
            and product.first_day
            <= previous_dates[0]
            <= previous_dates[1]
            <= product.last_day
            and (previous_dates[1] - previous_dates[0]).days < MAX_WINDOW_DAYS
        ):
            initial_dates = ()
            st.warning(
                tr(
                    "The selected period is unavailable in the new dataset. Choose a new date range."
                )
            )
    dates = st.date_input(
        tr("Sales date range"),
        initial_dates,
        min_value=product.first_day,
        max_value=product.last_day,
        format="YYYY-MM-DD",
        help=tr(
            "Select up to {limit} days, including both dates. Use the arrow keys in the calendar and Enter to select each date.",
            limit=MAX_WINDOW_DAYS,
        ),
        key=f"dates:{catalog.version}:{stock_code}",
    )
    st.session_state.history_selection = (catalog.version, stock_code, dates)
    if len(dates) != 2:
        st.info(tr("Select both a start and an end date."))
        return None
    first_day, last_day = dates
    if not 0 <= (last_day - first_day).days < MAX_WINDOW_DAYS:
        st.warning(tr("Choose a range of 1 to {limit} days.", limit=MAX_WINDOW_DAYS))
        return None
    return stock_code, first_day, last_day


def show_sales() -> None:
    refreshing_catalog = st.session_state.pop("refreshing_catalog", False)
    st.header(tr("1 · Choose history"))
    catalog = load_remote_catalog() if remote_serving else load_catalog()
    if catalog is None:
        st.info(tr("No validated dataset release is active."))
        return

    st.caption(tr("Dataset version: {version}", version=catalog.version))
    selection = select_history(catalog)
    if selection is None:
        return

    stock_code, first_day, last_day = selection
    days = load_window(catalog.version, stock_code, first_day, last_day)
    if days is None:
        if remote_serving:
            load_remote_catalog.clear()
            if not refreshing_catalog:
                st.session_state.refreshing_catalog = True
                st.rerun()
        st.warning(
            tr("The active dataset changed while loading sales. Try again shortly.")
        )
        return

    unavailable = sum(day.units is None for day in days)
    if unavailable:
        st.warning(
            tr(
                "Sales data is unavailable for {missing} of {total} days.",
                missing=unavailable,
                total=len(days),
            )
        )
    st.expander(tr("Daily historical sales"), expanded=bool(unavailable)).table(
        [
            {
                tr("Date"): day_label(day.day),
                tr("Eligible sales (units)"): (
                    str(day.units) if day.units is not None else tr("Unavailable")
                ),
            }
            for day in days
        ],
        hide_index=True,
    )
    if unavailable:
        st.info(tr("Choose a fully covered date range to run a comparison."))
        return
    demand = tuple(
        DailyDemand(day.day, day.units) for day in days if day.units is not None
    )
    show_comparison(demand, stock_code, catalog.version)


assets = Path(__file__).resolve().parent / "assets" / "brand"
st.set_page_config(page_title="ShelfTempo", page_icon=str(assets / "favicon-32.png"))
header, language = st.columns([3, 2])
with header:
    dark = getattr(st.context.theme, "type", None) == "dark"
    logo = "logo-on-dark.png" if dark else "logo-on-light.png"
    st.image(str(assets / logo), width=265)
language.selectbox("Language / Idioma", LANGUAGES, key="language")
st.write(
    tr(
        "Choose a product and period. Compare how two ordering rules affect service, average inventory and simulated cost."
    )
)
st.caption(tr("History → Shared inputs → Policies → Results"))
remote_serving = bool(os.getenv(DATABASE_URL_ENV))
if remote_serving or os.getenv("SHELFTEMPO_LOCAL_SERVING") == "1":
    try:
        show_sales()
    except ServingUnavailable:
        if remote_serving:
            st.error(tr("The sales database is unavailable. Try again shortly."))
        else:
            st.error(
                tr(
                    "The local sales database is unavailable. Check Docker and rerun the app."
                )
            )
else:
    st.info(tr("This preview is running. Connect a sales source to compare policies."))
