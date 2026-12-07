"""Entry point for the ShelfTempo preview."""

import os
from datetime import timedelta

import streamlit as st

from shelftempo.comparison_ui import show_comparison
from shelftempo.serving import (
    DATABASE_URL_ENV,
    MAX_WINDOW_DAYS,
    ServingUnavailable,
    load_catalog,
    load_window,
)
from shelftempo.simulation import DailyDemand


@st.cache_data(ttl=60, max_entries=1, show_spinner=False)
def load_remote_catalog():
    return load_catalog()


def show_sales() -> None:
    st.header("Historical sales")
    catalog = load_remote_catalog() if remote_serving else load_catalog()
    if catalog is None:
        st.info("No validated dataset release is active.")
        return

    st.caption(f"Dataset version: {catalog.version}")
    if not catalog.products:
        st.info("No products with daily sales data are available.")
        return

    products = {product.stock_code: product for product in catalog.products}
    stock_code = st.selectbox(
        "SKU",
        options=list(products),
        index=None,
        placeholder="Choose a product",
        format_func=lambda code: f"{code} · {products[code].label}",
        key=f"sku:{catalog.version}",
    )
    if stock_code is None:
        return

    product = products[stock_code]
    initial_days = min(29, (product.last_day - product.first_day).days)
    dates = st.date_input(
        "Sales date range",
        (product.first_day, product.first_day + timedelta(days=initial_days)),
        min_value=product.first_day,
        max_value=product.last_day,
        format="YYYY-MM-DD",
        help=(
            f"Select up to {MAX_WINDOW_DAYS} days, including both dates. "
            "With a keyboard, open the calendar, move with the arrow keys, "
            "and press Enter on each date."
        ),
        key=f"dates:{catalog.version}:{stock_code}",
    )
    if len(dates) != 2:
        st.info("Select both a start and an end date.")
        return
    first_day, last_day = dates
    if not 0 <= (last_day - first_day).days < MAX_WINDOW_DAYS:
        st.warning(f"Choose a range of 1 to {MAX_WINDOW_DAYS} days.")
        return

    days = load_window(catalog.version, stock_code, first_day, last_day)
    if days is None:
        st.warning("The active dataset changed. Rerun the app to load the new release.")
        return

    unavailable = sum(day.units is None for day in days)
    if unavailable:
        st.warning(f"Sales data is unavailable for {unavailable} of {len(days)} days.")
    st.expander("Daily historical sales", expanded=bool(unavailable)).table(
        [
            {
                "Date": day.day.isoformat(),
                "Eligible sales (units)": (
                    str(day.units) if day.units is not None else "Unavailable"
                ),
            }
            for day in days
        ],
        hide_index=True,
    )
    if unavailable:
        st.info("Choose a fully covered date range to run a comparison.")
        return
    demand = tuple(
        DailyDemand(day.day, day.units) for day in days if day.units is not None
    )
    show_comparison(demand, stock_code, catalog.version)


st.set_page_config(page_title="ShelfTempo")
st.title("ShelfTempo")
st.write("Inventory replenishment policy simulator.")
remote_serving = bool(os.getenv(DATABASE_URL_ENV))
if remote_serving or os.getenv("SHELFTEMPO_LOCAL_SERVING") == "1":
    try:
        show_sales()
    except ServingUnavailable:
        if remote_serving:
            st.error("The sales database is unavailable. Try again shortly.")
        else:
            st.error(
                "The local sales database is unavailable. Check Docker and rerun the app."
            )
else:
    st.info(
        "This preview is running. Scenario comparison will be available in a later version."
    )
