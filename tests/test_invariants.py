from datetime import date, timedelta
from decimal import Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from src.day_count import year_fraction
from src.elasticity import analyze_demand_sensitivity
from src.models import (
    BondSpec,
    BusinessDayConvention,
    DayCountConvention,
    Frequency,
)
from src.pricer import (
    YieldCurve,
    accrued_interest,
    dirty_price_from_ytm,
    price_bond,
    solve_ytm,
)
from src.schedule import generate_schedule


@given(
    coupon_bps=st.integers(min_value=50, max_value=1500),
    offset_days=st.integers(min_value=0, max_value=1400),
    dcc=st.sampled_from(list(DayCountConvention)),
    freq=st.sampled_from([Frequency.ANNUAL, Frequency.SEMI_ANNUAL, Frequency.QUARTERLY]),
)
@settings(max_examples=75)
def test_clean_dirty_parity_and_monotonicity(
    coupon_bps: int,
    offset_days: int,
    dcc: DayCountConvention,
    freq: Frequency,
) -> None:
    issue = date(2024, 1, 15)
    maturity = date(2029, 1, 15)
    settle = issue + timedelta(days=offset_days)

    bond = BondSpec(
        bond_id="HYP-1",
        face_value=Decimal("1000"),
        coupon_rate=Decimal(coupon_bps) / Decimal(10000),
        frequency=freq,
        issue_date=issue,
        maturity_date=maturity,
        day_count=dcc,
        bdc=BusinessDayConvention.UNADJUSTED,
    )
    curve = YieldCurve([0.5, 2.0, 5.0, 10.0], [0.04, 0.05, 0.055, 0.06])
    res = price_bond(bond, curve, settle)

    # Invariant 1: Dirty == Clean + Accrued
    assert res.dirty_price == res.clean_price + res.accrued_interest
    assert res.accrued_interest >= Decimal("0")

    # Invariant 2: Higher yield strictly lowers price
    sched = generate_schedule(bond)
    p_low_y = dirty_price_from_ytm(bond, sched, 0.03, settle)
    p_high_y = dirty_price_from_ytm(bond, sched, 0.08, settle)
    assert p_low_y > p_high_y


@given(ytm=st.floats(min_value=-0.02, max_value=0.25, allow_nan=False, allow_infinity=False))
@settings(max_examples=50)
def test_ytm_round_trip_determinism(ytm: float) -> None:
    bond = BondSpec(
        bond_id="RT-1",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.06"),
        frequency=Frequency.SEMI_ANNUAL,
        issue_date=date(2025, 1, 1),
        maturity_date=date(2030, 1, 1),
        day_count=DayCountConvention.THIRTY_360_US,
    )
    sched = generate_schedule(bond)
    settle = date(2026, 3, 15)
    target_price = dirty_price_from_ytm(bond, sched, ytm, settle)
    solved = solve_ytm(bond, sched, target_price, settle)
    assert abs(solved - ytm) < 1e-8


def test_par_bond_and_zero_accrued_on_coupon_date() -> None:
    bond = BondSpec(
        bond_id="PAR-1",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.06"),
        frequency=Frequency.SEMI_ANNUAL,
        issue_date=date(2025, 1, 1),
        maturity_date=date(2030, 1, 1),
        day_count=DayCountConvention.THIRTY_360_US,
        bdc=BusinessDayConvention.UNADJUSTED,
    )
    sched = generate_schedule(bond)
    settle = date(2026, 1, 1)  # Exact coupon date
    assert accrued_interest(bond, sched, settle) == Decimal("0")
    par_price = dirty_price_from_ytm(bond, sched, 0.06, settle)
    assert abs(par_price - 1000.0) < 1e-6


def test_adversarial_edge_cases() -> None:
    # 1. Leap year Feb 29 maturity + ACT/ACT ISDA
    leap_bond = BondSpec(
        bond_id="LEAP-1",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        frequency=Frequency.ANNUAL,
        issue_date=date(2024, 2, 29),
        maturity_date=date(2028, 2, 29),
        day_count=DayCountConvention.ACT_ACT_ISDA,
    )
    sched = generate_schedule(leap_bond)
    assert len(sched) == 5  # 4 coupons + 1 principal
    assert year_fraction(date(2024, 1, 1), date(2025, 1, 1), DayCountConvention.ACT_ACT_ISDA) == Decimal("1")

    # 2. Zero-coupon bond
    zero_bond = BondSpec(
        bond_id="ZERO-1",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0"),
        frequency=Frequency.ZERO,
        issue_date=date(2025, 1, 1),
        maturity_date=date(2028, 1, 1),
    )
    zero_sched = generate_schedule(zero_bond)
    assert len(zero_sched) == 1
    assert zero_sched[0].is_principal is True

    # 3. Short front stub (irregular first period)
    stub_bond = BondSpec(
        bond_id="STUB-1",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.08"),
        frequency=Frequency.SEMI_ANNUAL,
        issue_date=date(2025, 6, 14),
        maturity_date=date(2027, 1, 1),
    )
    stub_sched = generate_schedule(stub_bond)
    assert stub_sched[0].accrual_start == date(2025, 6, 14)
    assert stub_sched[0].accrual_end == date(2025, 7, 1)


def test_price_elasticity_of_demand_signs() -> None:
    bond = BondSpec(
        bond_id="ELAST-1",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.07"),
        frequency=Frequency.SEMI_ANNUAL,
        issue_date=date(2025, 1, 1),
        maturity_date=date(2030, 1, 1),
    )
    points = analyze_demand_sensitivity(bond, 0.06, date(2026, 4, 1), elasticity=-1.5)
    # When yield drops (-50 bps), price rises and downward-sloping demand drops
    assert points[0].price > points[2].price
    assert points[0].demand_qty < points[2].demand_qty
    assert points[0].arc_elasticity is not None and points[0].arc_elasticity < 0