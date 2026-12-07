"""Deterministic daily replenishment for one SKU with lost sales."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal


def _require_integer(value: int, name: str, minimum: int = 0) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer of at least {minimum}")


def _require_date(value: date, name: str) -> None:
    if type(value) is not date:
        raise ValueError(f"{name} must be a calendar date")


@dataclass(frozen=True)
class DailyDemand:
    day: date
    units: int

    def __post_init__(self) -> None:
        _require_date(self.day, "demand day")
        _require_integer(self.units, "demand units")


@dataclass(frozen=True)
class Delivery:
    due_on: date
    units: int

    def __post_init__(self) -> None:
        _require_date(self.due_on, "delivery date")
        _require_integer(self.units, "delivery units", minimum=1)


@dataclass(frozen=True)
class PeriodicOrderUpTo:
    first_review: date
    review_interval_days: int
    target_units: int

    def __post_init__(self) -> None:
        _require_date(self.first_review, "first review")
        _require_integer(self.review_interval_days, "review interval", minimum=1)
        _require_integer(self.target_units, "target units")

    def order_quantity(self, day: date, inventory_position: int) -> int:
        days_since_first_review = (day - self.first_review).days
        if (
            days_since_first_review < 0
            or days_since_first_review % self.review_interval_days
        ):
            return 0
        return max(0, self.target_units - inventory_position)


@dataclass(frozen=True)
class FixedLotReorderPoint:
    reorder_point: int
    lot_size: int

    def __post_init__(self) -> None:
        _require_integer(self.reorder_point, "reorder point")
        _require_integer(self.lot_size, "lot size", minimum=1)

    def order_quantity(self, day: date, inventory_position: int) -> int:
        return self.lot_size if inventory_position <= self.reorder_point else 0


@dataclass(frozen=True)
class CostRates:
    """Rates in a common currency per unit-day, per order, and per lost unit."""

    holding_per_unit_day: Decimal
    fixed_per_order: Decimal
    penalty_per_lost_unit: Decimal

    def __post_init__(self) -> None:
        for rate in (
            self.holding_per_unit_day,
            self.fixed_per_order,
            self.penalty_per_lost_unit,
        ):
            if not isinstance(rate, Decimal) or not rate.is_finite() or rate < 0:
                raise ValueError("cost rates must be finite, nonnegative Decimals")


@dataclass(frozen=True)
class DailyLedgerRow:
    day: date
    opening_stock: int
    receipts: int
    demand: int
    fulfilled: int
    lost_units: int
    closing_stock: int
    inventory_position_before_order: int
    order_placed: Delivery | None
    closing_pipeline_units: int


@dataclass(frozen=True)
class SimulationMetrics:
    fill_rate: float | None
    lost_units: int
    days_with_lost_sales: int
    mean_closing_stock: float
    order_count: int
    closing_pipeline_units: int
    total_cost: Decimal


@dataclass(frozen=True)
class SimulationResult:
    ledger: tuple[DailyLedgerRow, ...]
    closing_pipeline: tuple[Delivery, ...]
    metrics: SimulationMetrics


def _summarize(rows: Sequence[DailyLedgerRow], rates: CostRates) -> SimulationMetrics:
    demand = sum(row.demand for row in rows)
    fulfilled = sum(row.fulfilled for row in rows)
    lost_units = sum(row.lost_units for row in rows)
    stock_days = sum(row.closing_stock for row in rows)
    order_count = sum(row.order_placed is not None for row in rows)
    return SimulationMetrics(
        fill_rate=fulfilled / demand if demand else None,
        lost_units=lost_units,
        days_with_lost_sales=sum(row.lost_units > 0 for row in rows),
        mean_closing_stock=stock_days / len(rows),
        order_count=order_count,
        closing_pipeline_units=rows[-1].closing_pipeline_units,
        total_cost=(
            rates.holding_per_unit_day * stock_days
            + rates.fixed_per_order * order_count
            + rates.penalty_per_lost_unit * lost_units
        ),
    )


def simulate(
    demand: Sequence[DailyDemand],
    policy: PeriodicOrderUpTo | FixedLotReorderPoint,
    *,
    initial_stock: int,
    lead_time_days: int,
    cost_rates: CostRates,
    opening_pipeline: Sequence[Delivery] = (),
) -> SimulationResult:
    """Replay contiguous daily demand supplied in ascending date order.

    Opening stock is measured before receipts. Opening deliveries can arrive on
    the first day or later. Closing deliveries are grouped by due date. A None
    fill rate indicates zero demand.
    """
    _require_integer(initial_stock, "initial stock")
    _require_integer(lead_time_days, "lead time", minimum=1)
    if not demand:
        raise ValueError("demand must contain at least one day")

    first_day = demand[0].day
    outstanding: Counter[date] = Counter()
    for delivery in opening_pipeline:
        if delivery.due_on < first_day:
            raise ValueError("opening deliveries cannot be due before the first day")
        outstanding[delivery.due_on] += delivery.units

    pipeline_units = outstanding.total()
    stock = initial_stock
    rows: list[DailyLedgerRow] = []
    for day_offset, daily_demand in enumerate(demand):
        day = daily_demand.day
        if (day - first_day).days != day_offset:
            raise ValueError("demand dates must be contiguous and strictly increasing")

        opening_stock = stock
        receipts = outstanding.pop(day, 0)
        pipeline_units -= receipts
        stock += receipts
        fulfilled = min(stock, daily_demand.units)
        stock -= fulfilled
        inventory_position = stock + pipeline_units
        quantity = policy.order_quantity(day, inventory_position)
        order = None
        if quantity:
            order = Delivery(day + timedelta(days=lead_time_days), quantity)
            outstanding[order.due_on] += order.units
            pipeline_units += order.units

        rows.append(
            DailyLedgerRow(
                day=day,
                opening_stock=opening_stock,
                receipts=receipts,
                demand=daily_demand.units,
                fulfilled=fulfilled,
                lost_units=daily_demand.units - fulfilled,
                closing_stock=stock,
                inventory_position_before_order=inventory_position,
                order_placed=order,
                closing_pipeline_units=pipeline_units,
            )
        )

    return SimulationResult(
        ledger=tuple(rows),
        closing_pipeline=tuple(
            Delivery(day, units) for day, units in sorted(outstanding.items())
        ),
        metrics=_summarize(rows, cost_rates),
    )
