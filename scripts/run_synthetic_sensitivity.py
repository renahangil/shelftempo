"""Print a reproducible one-factor sensitivity analysis for both policies."""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from shelftempo.simulation import (
    CostRates,
    DailyDemand,
    FixedLotReorderPoint,
    PeriodicOrderUpTo,
    SimulationMetrics,
    simulate,
)

FIRST_DAY = date(2026, 1, 1)
DEMAND = tuple(
    DailyDemand(FIRST_DAY + timedelta(days=offset), units)
    for offset, units in enumerate((3, 5, 2, 8, 0, 4, 7, 3, 6, 2, 9, 1, 4, 5))
)
COST_RATES = CostRates(Decimal("0.25"), Decimal("2.50"), Decimal("3.00"))
COMMON_VARIANTS = (
    ("lead_time_days", "Lead time (days)", (1, 3)),
    ("initial_stock", "Initial stock (units)", (5, 15)),
)


@dataclass(frozen=True)
class Scenario:
    policy: PeriodicOrderUpTo | FixedLotReorderPoint
    initial_stock: int = 10
    lead_time_days: int = 2

    def metrics(self) -> SimulationMetrics:
        return simulate(
            DEMAND,
            self.policy,
            initial_stock=self.initial_stock,
            lead_time_days=self.lead_time_days,
            cost_rates=COST_RATES,
        ).metrics


def _value_and_delta(
    value: int | float | Decimal,
    reference: int | float | Decimal,
    decimals: int = 0,
) -> str:
    delta = round(value - reference, decimals)
    return f"{value:.{decimals}f} ({delta or 0:+.{decimals}f})"


def _print_row(
    label: str, metrics: SimulationMetrics, reference: SimulationMetrics
) -> None:
    fill_rate = "N/A"
    if metrics.fill_rate is not None and reference.fill_rate is not None:
        fill_rate = _value_and_delta(
            100 * metrics.fill_rate, 100 * reference.fill_rate, 2
        )
    values = (
        label,
        fill_rate,
        _value_and_delta(metrics.lost_units, reference.lost_units),
        _value_and_delta(metrics.days_with_lost_sales, reference.days_with_lost_sales),
        _value_and_delta(metrics.mean_closing_stock, reference.mean_closing_stock, 2),
        _value_and_delta(metrics.order_count, reference.order_count),
        _value_and_delta(
            metrics.closing_pipeline_units, reference.closing_pipeline_units
        ),
        _value_and_delta(metrics.total_cost, reference.total_cost, 2),
    )
    print("| " + " | ".join(values) + " |")


def _print_policy(
    name: str,
    baseline: Scenario,
    policy_variants: tuple[tuple[str, str, tuple[int, ...]], ...],
) -> None:
    print(f"\n## {name}\n")
    print(f"Baseline policy: {baseline.policy}\n")
    print(
        "| Scenario | Fill rate % (change in pp) | Lost units | Days with losses | "
        "Mean closing units | Orders | Outstanding units | Cost (CU) |"
    )
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    reference = baseline.metrics()
    _print_row("Baseline", reference, reference)
    for parameter, label, alternatives in COMMON_VARIANTS:
        for value in alternatives:
            variant = replace(baseline, **{parameter: value})
            _print_row(
                f"{label} {getattr(baseline, parameter)} to {value}",
                variant.metrics(),
                reference,
            )
    for parameter, label, alternatives in policy_variants:
        for value in alternatives:
            policy = replace(baseline.policy, **{parameter: value})
            variant = replace(baseline, policy=policy)
            _print_row(
                f"{label} {getattr(baseline.policy, parameter)} to {value}",
                variant.metrics(),
                reference,
            )


def main() -> None:
    print("# Synthetic replenishment sensitivity\n")
    demand_units = [day.units for day in DEMAND]
    print(f"Daily demand from {DEMAND[0].day} to {DEMAND[-1].day}: {demand_units}.")
    print(
        "Common baseline: 10 units of initial stock, 2-day lead time, no opening orders."
    )
    print(
        f"Illustrative costs in currency units (CU): holding {COST_RATES.holding_per_unit_day} "
        f"per closing unit-day, fixed {COST_RATES.fixed_per_order} per order, "
        f"penalty {COST_RATES.penalty_per_lost_unit} per lost unit."
    )
    print(
        "Each value is followed by its signed change from the same policy's baseline."
    )
    _print_policy(
        "Periodic order-up-to",
        Scenario(PeriodicOrderUpTo(FIRST_DAY, review_interval_days=3, target_units=19)),
        (
            ("review_interval_days", "Review interval (days)", (2, 4)),
            ("target_units", "Target S (units)", (15, 23)),
        ),
    )
    _print_policy(
        "Fixed-lot reorder point",
        Scenario(FixedLotReorderPoint(reorder_point=9, lot_size=12)),
        (
            ("reorder_point", "Reorder point s (units)", (6, 12)),
            ("lot_size", "Lot size Q (units)", (8, 16)),
        ),
    )


if __name__ == "__main__":
    main()
