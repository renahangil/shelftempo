"""Streamlit controls and results for the two replenishment policies."""

from decimal import Decimal

import plotly.graph_objects as go
import streamlit as st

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
    st.header("Compare replenishment policies")
    with st.expander("Simulation assumptions and data source"):
        st.write(
            "Both policies use the same daily eligible sales as a proxy for demand. "
            "Inventory, lost sales, supplier lead time, and costs are simulated. "
            "The initial pipeline is empty, receipts arrive at the start of the day, "
            "and orders are placed after demand is served. Unmet demand is lost."
        )
        st.write(
            "Costs combine daily holding costs on closing inventory, fixed costs per "
            "order, and penalties for lost units. The defaults are illustrative."
        )
        st.markdown(
            "Source: Daqing Chen, *Online Retail II*, UCI Machine Learning Repository. "
            "[DOI 10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D) · "
            "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). "
            "Eligible sales are aggregated by SKU and date."
        )

    with st.form("scenario"):
        st.subheader("Shared inputs")
        stock, lead = st.columns(2)
        initial_stock = stock.number_input(
            "Initial stock (units)", min_value=0, value=10
        )
        lead_time = lead.number_input(
            "Lead time (days)", min_value=1, value=2, key="lead_time"
        )
        holding, ordering, lost_sales = st.columns(3)
        holding_rate = holding.number_input(
            "Holding cost per unit-day", min_value=0.0, value=0.25, step=0.01
        )
        order_rate = ordering.number_input(
            "Fixed cost per order", min_value=0.0, value=2.50, step=0.01
        )
        lost_rate = lost_sales.number_input(
            "Penalty per lost unit", min_value=0.0, value=3.00, step=0.01
        )
        st.caption("Costs are in illustrative currency units.")

        periodic, fixed_lot = st.columns(2)
        periodic.subheader(PERIODIC)
        first_review = periodic.date_input(
            "First review date", first_day, min_value=first_day, max_value=last_day
        )
        interval = periodic.number_input("Review interval (days)", min_value=1, value=3)
        target = periodic.number_input(
            "Order-up-to target (units)", min_value=0, value=19
        )
        fixed_lot.subheader(FIXED_LOT)
        reorder_point = fixed_lot.number_input(
            "Reorder point (units)", min_value=0, value=9
        )
        lot_size = fixed_lot.number_input(
            "Order lot size (units)", min_value=1, value=12
        )
        submitted = st.form_submit_button("Run comparison", type="primary")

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
        except ValueError as error:
            st.error(f"Check the scenario inputs: {error}.")
        except OverflowError:
            st.error("The lead time exceeds the supported calendar range.")
        else:
            st.session_state.comparison = (selection, results)

    saved = st.session_state.get("comparison")
    if saved is not None and saved[0] == selection:
        st.header("Comparison results")
        st.caption(
            f"SKU {sku} · {first_day} to {last_day} · Dataset version: {version}"
        )
        _show_results(*saved[1])


def _show_results(periodic: SimulationResult, fixed_lot: SimulationResult) -> None:
    results = (periodic, fixed_lot)
    metrics = [result.metrics for result in results]
    fill_rates = [
        f"{metric.fill_rate:.2%}" if metric.fill_rate is not None else "N/A"
        for metric in metrics
    ]
    if periodic.metrics.fill_rate is None:
        st.write(
            "Total demand is zero. Unit fill rate is unavailable for both policies."
        )
    else:
        st.write(
            f"Unit fill rate: {PERIODIC} {fill_rates[0]}, {FIXED_LOT} {fill_rates[1]}."
        )
    st.table(
        [
            {
                "Policy": name,
                "Unit fill rate": fill_rate,
                "Lost units": metric.lost_units,
                "Days with unmet demand": metric.days_with_lost_sales,
                "Mean closing stock (units)": f"{metric.mean_closing_stock:.1f}",
                "Orders placed": metric.order_count,
                "Closing pipeline (units)": metric.closing_pipeline_units,
                "Modeled cost (currency units)": f"{metric.total_cost:.2f}",
            }
            for name, fill_rate, metric in zip(
                POLICIES, fill_rates, metrics, strict=True
            )
        ],
        hide_index=True,
    )

    st.subheader("Daily simulated closing inventory")
    if "_results_view" not in st.session_state:
        st.session_state._results_view = st.session_state.get(
            "results_view", RESULT_VIEWS[0]
        )
    view = st.radio(
        "Results view",
        RESULT_VIEWS,
        key="_results_view",
        help="The table lists the same daily closing inventory values as the chart.",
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
                name=name,
                mode="lines+markers",
                line={"dash": dash, "width": 3, "color": color},
                marker={"symbol": symbol},
                hovertemplate="%{x|%Y-%m-%d}: %{y} units",
            )
        figure.update_layout(
            xaxis={"title": "Date", "type": "date"},
            yaxis={"title": "Closing inventory (units)", "rangemode": "tozero"},
            legend={"orientation": "h", "y": 1.12},
            margin={"t": 40},
        )
        st.plotly_chart(
            figure,
            alt="Daily closing inventory for both policies. The same values follow in the table.",
        )
    st.table(
        [
            {"Date": day, f"{PERIODIC} (units)": first, f"{FIXED_LOT} (units)": second}
            for day, first, second in zip(dates, *closing_stock, strict=True)
        ],
        hide_index=True,
    )
