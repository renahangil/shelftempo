"""Compare both policies on one fully covered local serving window."""

import argparse
import hashlib
import json
from dataclasses import asdict
from datetime import date
from decimal import Decimal

from publish_local_serving import (
    DAILY_VERSION,
    local_psql,
    verify_target,
)

from shelftempo.local_postgres import PSQL, variables
from shelftempo.simulation import (
    CostRates,
    DailyDemand,
    FixedLotReorderPoint,
    PeriodicOrderUpTo,
    SimulationResult,
    simulate,
)

READ_WINDOW = """
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT json_build_object(
    'version', release.version,
    'days', (
        SELECT json_agg(
            json_build_array(sale_date, units_sold, is_covered) ORDER BY sale_date
        )
        FROM serving.daily_sales
        WHERE release_version = release.version AND stock_code = :'stock_code'
          AND sale_date BETWEEN :'first_day'::date AND :'last_day'::date
    )
)
FROM serving.dataset_release AS release
WHERE release.version = :'release_version'
  AND release.is_active AND release.validation_status = 'validated';
ROLLBACK;
"""


def _load_window(
    release: str, stock_code: str, first_day: date, last_day: date
) -> tuple[DailyDemand, ...]:
    output = local_psql(
        PSQL
        + variables(
            release_version=release,
            stock_code=stock_code,
            first_day=first_day,
            last_day=last_day,
        ),
        READ_WINDOW,
    )
    if not output:
        raise ValueError(
            "requested release is not active and validated on the local database"
        )

    rows = json.loads(output)["days"] or []
    expected_days = (last_day - first_day).days + 1
    if len(rows) != expected_days:
        raise ValueError(
            f"expected {expected_days} calendar rows, received {len(rows)}"
        )

    demand = []
    for offset, (sale_date, units, covered) in enumerate(rows):
        day = date.fromisoformat(sale_date)
        if (day - first_day).days != offset:
            raise ValueError("historical window has missing or duplicate dates")
        if not covered:
            raise ValueError(f"historical window includes an unavailable day: {day}")
        demand.append(DailyDemand(day, units))
    return tuple(demand)


def _summarize(result: SimulationResult) -> dict:
    return {
        **asdict(result.metrics),
        "fulfilled_units": sum(row.fulfilled for row in result.ledger),
        "received_units": sum(row.receipts for row in result.ledger),
        "ordered_units": sum(
            row.order_placed.units
            for row in result.ledger
            if row.order_placed is not None
        ),
        "final_stock": result.ledger[-1].closing_stock,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sku", required=True, help="Stock code in the active release")
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    parser.add_argument(
        "--release", default=DAILY_VERSION, help="Expected active release"
    )
    args = parser.parse_args()
    if args.end < args.start:
        parser.error("--end must be on or after --start")

    postgres = verify_target()
    demand = _load_window(args.release, args.sku, args.start, args.end)
    initial_stock, lead_time_days = 10, 2
    cost_rates = CostRates(Decimal("0.25"), Decimal("2.50"), Decimal("3.00"))
    policies = {
        "periodic_order_up_to": PeriodicOrderUpTo(args.start, 3, 19),
        "fixed_lot_reorder_point": FixedLotReorderPoint(9, 12),
    }
    series = "".join(f"{day.day},{day.units}\n" for day in demand)
    report = {
        "release": args.release,
        "postgres": postgres,
        "sku": args.sku,
        "start": args.start,
        "end": args.end,
        "covered_days": len(demand),
        "covered_zero_days": sum(day.units == 0 for day in demand),
        "demand_units": sum(day.units for day in demand),
        "demand_sha256": hashlib.sha256(series.encode("utf-8")).hexdigest(),
        "scenario": {
            "initial_stock": initial_stock,
            "opening_pipeline": [],
            "lead_time_days": lead_time_days,
            "cost_rates": asdict(cost_rates),
            "cost_unit": "illustrative currency units",
        },
        "policies": {
            name: {
                "parameters": asdict(policy),
                "metrics": _summarize(
                    simulate(
                        demand,
                        policy,
                        initial_stock=initial_stock,
                        lead_time_days=lead_time_days,
                        cost_rates=cost_rates,
                    )
                ),
            }
            for name, policy in policies.items()
        },
    }
    print(json.dumps(report, default=str, indent=2))


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(str(error)) from None
