"""Streamlit controls and results for the two replenishment policies."""

from datetime import date
from decimal import Decimal

import plotly.graph_objects as go
import streamlit as st

from shelftempo.i18n import day_label, number, tr
from shelftempo.simulation import (
    CostRates,
    DailyDemand,
    FixedLotReorderPoint,
    PeriodicOrderUpTo,
    SimulationResult,
    simulate,
)


PERIODIC = "Periodic order-up-to"
FIXED_LOT = "Reorder point with fixed lot"
POLICIES = (PERIODIC, FIXED_LOT)
RESULT_VIEWS = ("Chart and table", "Table only")


def show_comparison(demand: tuple[DailyDemand, ...], sku: str, version: str) -> None:
    """Run and display a comparison for a fully covered selection."""
    first_day, last_day = demand[0].day, demand[-1].day
    selection = (version, sku, first_day, last_day)
    st.header(tr("2 · Set shared inputs"))
    with st.expander(tr("Simulation assumptions and data source")):
        st.write(
            tr(
                "Both policies use eligible sales as a proxy for demand. The initial pipeline is empty. Deliveries arrive before sales and orders are placed after sales. Unmet units are lost. Inventory, lead time and costs are simulated."
            )
        )
        st.markdown(
            tr("Source")
            + ": Daqing Chen, *Online Retail II* · [UCI](https://doi.org/10.24432/C5CG6D) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)"
        )

    stock, lead = st.columns(2)
    initial_stock = stock.number_input(
        tr("Initial stock (units)"), min_value=0, value=10, key="initial_stock"
    )
    lead_time = lead.number_input(
        tr("Lead time (days)"),
        min_value=1,
        value=2,
        key="lead_time",
        help=tr("Days between placing an order and receiving it."),
    )
    holding, ordering, lost_sales = st.columns(3)
    holding_rate = holding.number_input(
        tr("Holding cost per unit-day"),
        min_value=0.0,
        value=0.25,
        step=0.01,
        key="holding",
    )
    order_rate = ordering.number_input(
        tr("Fixed cost per order"), min_value=0.0, value=2.50, step=0.01, key="ordering"
    )
    lost_rate = lost_sales.number_input(
        tr("Penalty per lost unit"), min_value=0.0, value=3.00, step=0.01, key="lost"
    )
    st.caption(tr("Costs are in illustrative currency units."))

    st.header(tr("3 · Configure policies"))
    periodic, fixed_lot = st.columns(2)
    periodic.subheader(tr(PERIODIC))
    first_review = periodic.date_input(
        tr("First review date"),
        first_day,
        min_value=first_day,
        max_value=last_day,
        key=f"review:{first_day}:{last_day}",
    )
    interval = periodic.number_input(
        tr("Review interval (days)"), min_value=1, value=3, key="interval"
    )
    target = periodic.number_input(
        tr("Order-up-to target (units)"), min_value=0, value=19, key="target"
    )
    fixed_lot.subheader(tr(FIXED_LOT))
    reorder_point = fixed_lot.number_input(
        tr("Reorder point (units)"), min_value=0, value=9, key="point"
    )
    lot_size = fixed_lot.number_input(
        tr("Order lot size (units)"), min_value=1, value=12, key="lot"
    )
    periodic.caption(
        tr(
            "Review every {days} days and replenish up to {units} units.",
            days=interval,
            units=target,
        )
    )
    fixed_lot.caption(
        tr(
            "Order {lot} units when the inventory position reaches {point} units or less.",
            lot=lot_size,
            point=reorder_point,
        )
    )
    settings = (
        initial_stock,
        lead_time,
        holding_rate,
        order_rate,
        lost_rate,
        first_review,
        interval,
        target,
        reorder_point,
        lot_size,
    )
    submitted = st.button(tr("Run comparison"), type="primary")

    if submitted:
        st.session_state.pop("comparison", None)
        try:
            common_inputs = {
                "initial_stock": initial_stock,
                "lead_time_days": lead_time,
                "cost_rates": CostRates(
                    Decimal(str(holding_rate)),
                    Decimal(str(order_rate)),
                    Decimal(str(lost_rate)),
                ),
            }
            policies = (
                PeriodicOrderUpTo(first_review, interval, target),
                FixedLotReorderPoint(reorder_point, lot_size),
            )
            results = tuple(
                simulate(demand, policy, **common_inputs) for policy in policies
            )
        except ValueError:
            st.error(tr("Check the scenario inputs."))
        except OverflowError:
            st.error(tr("The lead time exceeds the supported calendar range."))
        else:
            st.session_state.comparison = (selection, results, settings)

    saved = st.session_state.get("comparison")
    if saved is not None and saved[0] == selection:
        if saved[2] != settings:
            st.info(tr("Settings changed. Run comparison again to update results."))
            return
        st.header(tr("4 · Interpret results"))
        st.caption(
            tr(
                "SKU {sku} · {start} to {end} · Dataset version: {version}",
                sku=sku,
                start=day_label(first_day),
                end=day_label(last_day),
                version=version,
            )
        )
        _show_results(*saved[1])


def _show_results(periodic: SimulationResult, fixed_lot: SimulationResult) -> None:
    results = (periodic, fixed_lot)
    metrics = [result.metrics for result in results]
    fill_rates = [
        number(metric.fill_rate, ".2%") if metric.fill_rate is not None else "N/A"
        for metric in metrics
    ]
    if periodic.metrics.fill_rate is None:
        st.write(
            tr("Total demand is zero. Unit fill rate is unavailable for both policies.")
        )
    else:
        st.write(
            tr(
                "Service difference (periodic minus fixed lot): {delta} percentage points.",
                delta=number(
                    (metrics[0].fill_rate - metrics[1].fill_rate) * 100, "+.2f"
                ),
            )
        )
    st.write(
        tr(
            "Compared with the fixed-lot policy, periodic review changes average stock by {stock} units and simulated cost by {cost} currency units. Zero means a tie.",
            stock=number(
                metrics[0].mean_closing_stock - metrics[1].mean_closing_stock, "+.1f"
            ),
            cost=number(metrics[0].total_cost - metrics[1].total_cost, "+.2f"),
        )
    )
    st.table(
        [
            {
                tr("Policy"): tr(name),
                tr("Unit fill rate"): fill_rate,
                tr("Lost units"): metric.lost_units,
                tr("Days with unmet demand"): metric.days_with_lost_sales,
                tr("Mean closing stock (units)"): number(
                    metric.mean_closing_stock, ".1f"
                ),
                tr("Orders placed"): metric.order_count,
                tr("Closing pipeline (units)"): metric.closing_pipeline_units,
                tr("Modeled cost (currency units)"): number(metric.total_cost, ".2f"),
            }
            for name, fill_rate, metric in zip(
                POLICIES, fill_rates, metrics, strict=True
            )
        ],
        hide_index=True,
    )

    st.subheader(tr("Daily simulated closing inventory"))
    if "_results_view" not in st.session_state:
        st.session_state._results_view = st.session_state.get(
            "results_view", RESULT_VIEWS[0]
        )
    view_labels = {option: tr(option) for option in RESULT_VIEWS}
    view = st.radio(
        tr("Results view"),
        RESULT_VIEWS,
        format_func=view_labels.__getitem__,
        key="_results_view",
        help=tr(
            "The table lists the same daily closing inventory values as the chart."
        ),
    )
    st.session_state.results_view = view
    dates = [row.day.isoformat() for row in periodic.ledger]
    closing_stock = [[row.closing_stock for row in result.ledger] for result in results]
    if view == RESULT_VIEWS[0]:
        figure = go.Figure()
        for name, units, dash, symbol, color in zip(
            POLICIES,
            closing_stock,
            ("solid", "dash"),
            ("circle", "diamond"),
            ("#0068C9", "#A04E0A"),
            strict=True,
        ):
            figure.add_scatter(
                x=dates,
                y=units,
                name=tr(name),
                mode="lines+markers",
                line={"dash": dash, "width": 3, "color": color},
                marker={"symbol": symbol},
                hovertemplate="%{x}: %{y} " + tr("units"),
            )
        figure.update_layout(
            xaxis={"title": tr("Date"), "type": "date"},
            yaxis={"title": tr("Closing inventory (units)"), "rangemode": "tozero"},
            legend={"orientation": "h", "y": 1.12},
            margin={"t": 40},
        )
        st.plotly_chart(
            figure,
            alt=tr(
                "Daily closing inventory for both policies. The same values follow in the table."
            ),
        )
    st.table(
        [
            {
                tr("Date"): day_label(date.fromisoformat(day)),
                f"{tr(PERIODIC)} ({tr('units')})": first,
                f"{tr(FIXED_LOT)} ({tr('units')})": second,
            }
            for day, first, second in zip(dates, *closing_stock, strict=True)
        ],
        hide_index=True,
    )
