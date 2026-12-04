import time
from datetime import date
from decimal import Decimal

import numpy as np

from src.elasticity import analyze_demand_sensitivity
from src.models import (
    BondSpec,
    BusinessDayConvention,
    DayCountConvention,
    Frequency,
)
from src.pricer import YieldCurve, price_bond


def run_sample_portfolio() -> None:
    curve = YieldCurve(
        tenors=[0.25, 0.5, 1.0, 2.0, 5.0, 10.0],
        zero_rates=[0.052, 0.054, 0.056, 0.058, 0.061, 0.064],
    )
    settle = date(2026, 4, 15)

    bonds = [
        BondSpec(
            bond_id="CORP-FIXED-6.5",
            face_value=Decimal("1000"),
            coupon_rate=Decimal("0.065"),
            frequency=Frequency.SEMI_ANNUAL,
            issue_date=date(2024, 1, 15),
            maturity_date=date(2029, 1, 15),
            day_count=DayCountConvention.THIRTY_360_US,
        ),
        BondSpec(
            bond_id="SOV-LEAP-ACTACT",
            face_value=Decimal("1000"),
            coupon_rate=Decimal("0.058"),
            frequency=Frequency.ANNUAL,
            issue_date=date(2024, 2, 29),
            maturity_date=date(2030, 2, 28),
            day_count=DayCountConvention.ACT_ACT_ISDA,
        ),
        BondSpec(
            bond_id="ZERO-COUPON-3Y",
            face_value=Decimal("1000"),
            coupon_rate=Decimal("0"),
            frequency=Frequency.ZERO,
            issue_date=date(2025, 1, 1),
            maturity_date=date(2028, 1, 1),
            day_count=DayCountConvention.ACT_365F,
            bdc=BusinessDayConvention.FOLLOWING,
        ),
    ]

    print("=== Sample Portfolio Valuation ===")
    for b in bonds:
        res = price_bond(b, curve, settle)
        print(
            f"{res.bond_id:16s} | Dirty: {res.dirty_price:10.4f} | "
            f"Clean: {res.clean_price:10.4f} | Accrued: {res.accrued_interest:8.4f} | "
            f"YTM: {res.ytm*100:6.3f}% | ModDur: {res.modified_duration:5.3f} | DV01: {res.dv01:6.4f}"
        )

    print("\n=== Price Elasticity of Demand (CORP-FIXED-6.5, Ed=-1.5) ===")
    demand = analyze_demand_sensitivity(bonds[0], 0.061, settle, base_qty=1000.0, elasticity=-1.5)
    for pt in demand:
        ed_str = f"{pt.arc_elasticity:6.3f}" if pt.arc_elasticity is not None else "  base"
        print(
            f"Shock: {pt.yield_shock_bps:+4d} bps | Price: {pt.price:9.4f} | "
            f"Qty: {pt.demand_qty:8.2f} | Notional: {pt.total_notional:12.2f} | Arc Ed: {ed_str}"
        )


def run_benchmark(n_bonds: int = 1000) -> None:
    curve = YieldCurve([0.5, 2.0, 5.0, 10.0], [0.05, 0.055, 0.06, 0.065])
    settle = date(2026, 4, 15)
    sample = BondSpec(
        bond_id="BENCH",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.065"),
        frequency=Frequency.SEMI_ANNUAL,
        issue_date=date(2024, 1, 15),
        maturity_date=date(2034, 1, 15),
        day_count=DayCountConvention.ACT_ACT_ISDA,
    )

    latencies_ms: list[float] = []
    t_total_start = time.perf_counter_ns()
    for _ in range(n_bonds):
        t0 = time.perf_counter_ns()
        price_bond(sample, curve, settle)
        latencies_ms.append((time.perf_counter_ns() - t0) / 1_000_000.0)
    total_sec = (time.perf_counter_ns() - t_total_start) / 1e9

    arr = np.array(latencies_ms)
    print(f"\n=== Benchmark ({n_bonds} bonds) ===")
    print(f"Total time : {total_sec:.3f} s ({n_bonds / total_sec:.1f} bonds/sec)")
    print(
        f"Latency ms : p50={np.percentile(arr, 50):.4f} | "
        f"p95={np.percentile(arr, 95):.4f} | p99={np.percentile(arr, 99):.4f}"
    )


if __name__ == "__main__":
    run_sample_portfolio()
    run_benchmark(1000)