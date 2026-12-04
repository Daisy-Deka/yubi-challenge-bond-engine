import calendar
from datetime import date, timedelta
from decimal import Decimal

from src.day_count import year_fraction
from src.models import BondSpec, BusinessDayConvention, CashFlow, Frequency


def _subtract_months(d: date, months: int) -> date:
    """Subtract a number of calendar months, clamping to month-end if needed."""
    total_months = (d.year * 12 + (d.month - 1)) - months
    year = total_months // 12
    month = (total_months % 12) + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(d.day, last_day))


def is_business_day(d: date, holidays: frozenset[date]) -> bool:
    """Return True if d is Monday-Friday and not in the holiday calendar."""
    return d.weekday() < 5 and d not in holidays


def adjust_business_day(
    d: date,
    bdc: BusinessDayConvention,
    holidays: frozenset[date],
) -> date:
    """Shift a date onto a valid business day according to the convention."""
    if bdc == BusinessDayConvention.UNADJUSTED or is_business_day(d, holidays):
        return d

    if bdc == BusinessDayConvention.FOLLOWING:
        curr = d + timedelta(days=1)
        while not is_business_day(curr, holidays):
            curr += timedelta(days=1)
        return curr

    if bdc == BusinessDayConvention.PRECEDING:
        curr = d - timedelta(days=1)
        while not is_business_day(curr, holidays):
            curr -= timedelta(days=1)
        return curr

    if bdc == BusinessDayConvention.MODIFIED_FOLLOWING:
        curr = d + timedelta(days=1)
        while not is_business_day(curr, holidays):
            curr += timedelta(days=1)
        if curr.month != d.month:
            curr = d - timedelta(days=1)
            while not is_business_day(curr, holidays):
                curr -= timedelta(days=1)
        return curr

    raise ValueError(f"Unsupported business day convention: {bdc}")


def generate_schedule(bond: BondSpec) -> list[CashFlow]:
    """Generate deterministic coupon and principal cash flows backward from maturity."""
    if bond.maturity_date <= bond.issue_date:
        raise ValueError("maturity_date must be strictly after issue_date")

    if bond.frequency == Frequency.ZERO:
        pay_date = adjust_business_day(bond.maturity_date, bond.bdc, bond.holidays)
        return [
            CashFlow(
                accrual_start=bond.issue_date,
                accrual_end=bond.maturity_date,
                payment_date=pay_date,
                amount=bond.face_value,
                is_principal=True,
            )
        ]

    step_months = 12 // bond.frequency.value
    boundaries: list[date] = [bond.maturity_date]
    k = 1
    while True:
        prev = _subtract_months(bond.maturity_date, k * step_months)
        if prev <= bond.issue_date:
            boundaries.append(bond.issue_date)
            break
        boundaries.append(prev)
        k += 1

    boundaries.reverse()

    cash_flows: list[CashFlow] = []
    for i in range(len(boundaries) - 1):
        acc_start = boundaries[i]
        acc_end = boundaries[i + 1]
        pay_date = adjust_business_day(acc_end, bond.bdc, bond.holidays)
        dcf = year_fraction(acc_start, acc_end, bond.day_count)
        coupon_amt = bond.face_value * bond.coupon_rate * dcf

        cash_flows.append(
            CashFlow(
                accrual_start=acc_start,
                accrual_end=acc_end,
                payment_date=pay_date,
                amount=coupon_amt,
                is_principal=False,
            )
        )

    final_pay_date = adjust_business_day(bond.maturity_date, bond.bdc, bond.holidays)
    cash_flows.append(
        CashFlow(
            accrual_start=boundaries[-2],
            accrual_end=bond.maturity_date,
            payment_date=final_pay_date,
            amount=bond.face_value,
            is_principal=True,
        )
    )
    return cash_flows