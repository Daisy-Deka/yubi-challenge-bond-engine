import math
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from src.day_count import year_fraction
from src.models import BondSpec, CashFlow, Frequency, PricingResult
from src.schedule import generate_schedule


class YieldCurve:
    """Zero-rate yield curve with linear interpolation and flat extrapolation."""

    def __init__(self, tenors: list[float], zero_rates: list[float]) -> None:
        if len(tenors) != len(zero_rates) or not tenors:
            raise ValueError("tenors and zero_rates must be non-empty and equal length")
        pairs = sorted(zip(tenors, zero_rates), key=lambda x: x[0])
        self.tenors = [p[0] for p in pairs]
        self.zero_rates = [p[1] for p in pairs]

    def zero_rate(self, t: float) -> float:
        if t <= self.tenors[0]:
            return self.zero_rates[0]
        if t >= self.tenors[-1]:
            return self.zero_rates[-1]
        for i in range(len(self.tenors) - 1):
            t0, t1 = self.tenors[i], self.tenors[i + 1]
            if t0 <= t <= t1:
                w = (t - t0) / (t1 - t0)
                return self.zero_rates[i] + w * (self.zero_rates[i + 1] - self.zero_rates[i])
        return self.zero_rates[-1]

    def discount_factor(self, t: float) -> float:
        if t <= 0.0:
            return 1.0
        return math.exp(-self.zero_rate(t) * t)


def accrued_interest(
    bond: BondSpec,
    schedule: list[CashFlow],
    settlement_date: date,
) -> Decimal:
    """Compute exact accrued interest at settlement_date."""
    if bond.frequency == Frequency.ZERO or settlement_date <= bond.issue_date:
        return Decimal("0")

    for cf in schedule:
        if not cf.is_principal and cf.accrual_start <= settlement_date < cf.accrual_end:
            full_period = year_fraction(cf.accrual_start, cf.accrual_end, bond.day_count)
            elapsed = year_fraction(cf.accrual_start, settlement_date, bond.day_count)
            if full_period == Decimal("0"):
                return Decimal("0")
            return cf.amount * (elapsed / full_period)
    return Decimal("0")


def dirty_price_from_ytm(
    bond: BondSpec,
    schedule: list[CashFlow],
    ytm: float,
    settlement_date: date,
) -> float:
    """Discount future cash flows using periodic compounding at ytm."""
    freq = bond.frequency.value if bond.frequency != Frequency.ZERO else 1
    terms: list[float] = []
    for cf in schedule:
        if cf.payment_date > settlement_date:
            t = float(year_fraction(settlement_date, cf.payment_date, bond.day_count))
            df = (1.0 + ytm / freq) ** (-freq * t)
            terms.append(float(cf.amount) * df)
    return math.fsum(terms)


def dirty_price_from_curve(
    bond: BondSpec,
    schedule: list[CashFlow],
    curve: YieldCurve,
    settlement_date: date,
) -> float:
    """Discount future cash flows against a continuous zero-rate YieldCurve."""
    terms: list[float] = []
    for cf in schedule:
        if cf.payment_date > settlement_date:
            t = float(year_fraction(settlement_date, cf.payment_date, bond.day_count))
            terms.append(float(cf.amount) * curve.discount_factor(t))
    return math.fsum(terms)


def solve_ytm(
    bond: BondSpec,
    schedule: list[CashFlow],
    target_dirty_price: float,
    settlement_date: date,
    tol: float = 1e-11,
) -> float:
    """Solve for Yield to Maturity via deterministic bisection."""
    low, high = -0.50, 2.00
    f_low = dirty_price_from_ytm(bond, schedule, low, settlement_date) - target_dirty_price
    f_high = dirty_price_from_ytm(bond, schedule, high, settlement_date) - target_dirty_price

    if f_low * f_high > 0:
        raise ValueError("Target price is outside the solvable YTM bracket [-50%, 200%]")

    for _ in range(100):
        mid = 0.5 * (low + high)
        f_mid = dirty_price_from_ytm(bond, schedule, mid, settlement_date) - target_dirty_price
        if abs(f_mid) < tol or (high - low) < tol:
            return mid
        if f_low * f_mid <= 0:
            high = mid
            f_high = f_mid
        else:
            low = mid
            f_low = f_mid
    return 0.5 * (low + high)


def price_bond(
    bond: BondSpec,
    curve: YieldCurve,
    settlement_date: date,
) -> PricingResult:
    """Full valuation: dirty/clean price, accrued interest, YTM, duration, convexity, DV01."""
    schedule = generate_schedule(bond)
    dirty_f = dirty_price_from_curve(bond, schedule, curve, settlement_date)
    accrued = accrued_interest(bond, schedule, settlement_date)

    dirty_dec = Decimal(str(dirty_f)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    accrued_dec = accrued.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    clean_dec = dirty_dec - accrued_dec

    ytm = solve_ytm(bond, schedule, dirty_f, settlement_date)

    dy = 1e-4  # 1 basis point (0.01%)
    p_up = dirty_price_from_ytm(bond, schedule, ytm + dy, settlement_date)
    p_dn = dirty_price_from_ytm(bond, schedule, ytm - dy, settlement_date)

    mod_duration = -(p_up - p_dn) / (2.0 * dy * dirty_f) if dirty_f > 0 else 0.0
    convexity = (p_up - 2.0 * dirty_f + p_dn) / ((dy ** 2) * dirty_f) if dirty_f > 0 else 0.0
    dv01 = (p_dn - p_up) / 2.0

    return PricingResult(
        bond_id=bond.bond_id,
        dirty_price=dirty_dec,
        clean_price=clean_dec,
        accrued_interest=accrued_dec,
        ytm=ytm,
        modified_duration=mod_duration,
        convexity=convexity,
        dv01=dv01,
    )