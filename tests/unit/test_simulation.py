"""Check the replenishment ledger against synthetic, hand-calculated cases."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from shelftempo.simulation import (
    CostRates,
    DailyDemand,
    Delivery,
    FixedLotReorderPoint,
    PeriodicOrderUpTo,
    SimulationMetrics,
    simulate,
)

START = date(2026, 1, 1)
RATES = CostRates(Decimal("0.25"), Decimal("2.50"), Decimal("3"))


def demand_series(*units):
    return tuple(
        DailyDemand(START + timedelta(days=offset), quantity)
        for offset, quantity in enumerate(units)
    )


def test_fixed_lot_matches_the_reference_example():
    result = simulate(
        demand_series(4, 6),
        FixedLotReorderPoint(reorder_point=2, lot_size=4),
        initial_stock=5,
        lead_time_days=1,
        cost_rates=RATES,
    )

    first, second = result.ledger
    assert (first.closing_stock, second.closing_stock) == (1, 0)
    assert (first.receipts, second.receipts) == (0, 4)
    assert (first.lost_units, second.lost_units) == (0, 1)
    assert first.order_placed == Delivery(date(2026, 1, 2), 4)
    assert second.order_placed == Delivery(date(2026, 1, 3), 4)
    assert result.closing_pipeline == (second.order_placed,)
    assert result.metrics == SimulationMetrics(0.9, 1, 1, 0.5, 2, 4, Decimal("8.25"))


def test_periodic_review_counts_outstanding_units_and_merges_due_receipts():
    result = simulate(
        demand_series(3, 2, 2, 1, 0, 0),
        PeriodicOrderUpTo(date(2026, 1, 2), review_interval_days=2, target_units=8),
        initial_stock=4,
        lead_time_days=2,
        opening_pipeline=(Delivery(START, 2), Delivery(date(2026, 1, 4), 4)),
        cost_rates=RATES,
    )

    assert [row.receipts for row in result.ledger] == [2, 0, 0, 7, 0, 2]
    assert [row.closing_stock for row in result.ledger] == [3, 1, 0, 6, 6, 8]
    assert [row.lost_units for row in result.ledger] == [0, 0, 1, 0, 0, 0]
    assert [row.inventory_position_before_order for row in result.ledger] == [
        7,
        5,
        7,
        6,
        8,
        8,
    ]
    assert [row.order_placed for row in result.ledger] == [
        None,
        Delivery(date(2026, 1, 4), 3),
        None,
        Delivery(date(2026, 1, 6), 2),
        None,
        None,
    ]
    assert result.closing_pipeline == ()
    assert result.metrics == SimulationMetrics(0.875, 1, 1, 4, 2, 0, Decimal("14"))


def test_fixed_lot_orders_once_at_the_threshold_and_counts_outstanding_units():
    result = simulate(
        demand_series(0, 0, 0, 0, 0),
        FixedLotReorderPoint(reorder_point=3, lot_size=2),
        initial_stock=0,
        lead_time_days=3,
        opening_pipeline=(Delivery(date(2026, 1, 5), 1),),
        cost_rates=RATES,
    )

    assert [row.inventory_position_before_order for row in result.ledger] == [
        1,
        3,
        5,
        5,
        5,
    ]
    assert [row.order_placed for row in result.ledger] == [
        Delivery(date(2026, 1, 4), 2),
        Delivery(date(2026, 1, 5), 2),
        None,
        None,
        None,
    ]
    assert [row.receipts for row in result.ledger] == [0, 0, 0, 2, 3]
    assert result.metrics == SimulationMetrics(None, 0, 0, 1.4, 2, 0, Decimal("6.75"))


@pytest.mark.parametrize(
    "policy", [FixedLotReorderPoint(4, 3), PeriodicOrderUpTo(START, 2, 7)]
)
@pytest.mark.parametrize("lead_time_days", [1, 2, 8])
@pytest.mark.parametrize("units", [(0, 0, 0, 0), (1, 14, 0, 3, 8, 2), (20, 20, 20)])
def test_both_policies_conserve_stock_and_pipeline(policy, lead_time_days, units):
    history = demand_series(*units)
    stock = 2
    deliveries = [Delivery(START, 1), Delivery(START + timedelta(days=4), 5)]
    result = simulate(
        history,
        policy,
        initial_stock=stock,
        lead_time_days=lead_time_days,
        opening_pipeline=deliveries,
        cost_rates=RATES,
    )

    for demand, row in zip(history, result.ledger, strict=True):
        due_today = sum(
            delivery.units for delivery in deliveries if delivery.due_on == demand.day
        )
        deliveries = [
            delivery for delivery in deliveries if delivery.due_on > demand.day
        ]
        assert row.day == demand.day
        assert row.opening_stock == stock
        assert row.receipts == due_today
        assert row.fulfilled == min(demand.units, stock + due_today)
        assert row.fulfilled + row.lost_units == demand.units
        assert row.closing_stock == stock + due_today - row.fulfilled >= 0
        assert row.inventory_position_before_order == row.closing_stock + sum(
            delivery.units for delivery in deliveries
        )
        if row.order_placed:
            assert row.order_placed.due_on == demand.day + timedelta(
                days=lead_time_days
            )
            deliveries.append(row.order_placed)
        assert row.closing_pipeline_units == sum(
            delivery.units for delivery in deliveries
        )
        stock = row.closing_stock

    assert {
        delivery.due_on: delivery.units for delivery in result.closing_pipeline
    } == {
        day: sum(delivery.units for delivery in deliveries if delivery.due_on == day)
        for day in {delivery.due_on for delivery in deliveries}
    }
    if not sum(units):
        assert result.metrics.fill_rate is None


@pytest.mark.parametrize(
    "history",
    [
        (),
        (DailyDemand(START, 0), DailyDemand(START, 1)),
        (DailyDemand(START, 0), DailyDemand(START + timedelta(days=2), 1)),
        tuple(reversed(demand_series(1, 2))),
    ],
)
def test_rejects_empty_or_noncontiguous_history(history):
    with pytest.raises(ValueError, match="demand"):
        simulate(
            history,
            FixedLotReorderPoint(0, 1),
            initial_stock=0,
            lead_time_days=1,
            cost_rates=RATES,
        )


@pytest.mark.parametrize(
    ("initial_stock", "lead_time_days", "opening_pipeline", "message"),
    [
        (-1, 1, (), "initial stock"),
        (0, 0, (), "lead time"),
        (0, 1.5, (), "lead time"),
        (0, 1, (Delivery(START - timedelta(days=1), 1),), "opening deliveries"),
    ],
)
def test_rejects_invalid_opening_state(
    initial_stock, lead_time_days, opening_pipeline, message
):
    with pytest.raises(ValueError, match=message):
        simulate(
            demand_series(1),
            FixedLotReorderPoint(0, 1),
            initial_stock=initial_stock,
            lead_time_days=lead_time_days,
            opening_pipeline=opening_pipeline,
            cost_rates=RATES,
        )


@pytest.mark.parametrize(
    ("factory", "args", "message"),
    [
        (DailyDemand, (START, -1), "demand units"),
        (DailyDemand, (START, True), "demand units"),
        (Delivery, (START, 0), "delivery units"),
        (PeriodicOrderUpTo, (START, 0, 5), "review interval"),
        (PeriodicOrderUpTo, (START, 1, -1), "target units"),
        (FixedLotReorderPoint, (-1, 4), "reorder point"),
        (FixedLotReorderPoint, (0, 0), "lot size"),
        (CostRates, (Decimal(0), Decimal(0), Decimal("NaN")), "cost rates"),
        (CostRates, (Decimal(0), Decimal("-1"), Decimal(0)), "cost rates"),
    ],
)
def test_rejects_invalid_parameters(factory, args, message):
    with pytest.raises(ValueError, match=message):
        factory(*args)
