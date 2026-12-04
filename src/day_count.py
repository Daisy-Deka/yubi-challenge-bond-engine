import calendar
from datetime import date
from decimal import Decimal

from src.models import DayCountConvention


def year_fraction(
    start: date,
    end: date,
    convention: DayCountConvention,
) -> Decimal:
    """Return the exact year fraction between start (inclusive) and end (exclusive)."""
    if end < start:
        raise ValueError(f"end date {end} cannot be before start date {start}")
    if start == end:
        return Decimal("0")

    if convention == DayCountConvention.ACT_360:
        return Decimal((end - start).days) / Decimal(360)

    if convention == DayCountConvention.ACT_365F:
        return Decimal((end - start).days) / Decimal(365)

    if convention == DayCountConvention.THIRTY_360_US:
        d1, m1, y1 = start.day, start.month, start.year
        d2, m2, y2 = end.day, end.month, end.year
        if d1 == 31:
            d1 = 30
        if d2 == 31 and d1 == 30:
            d2 = 30
        days = 360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1)
        return Decimal(days) / Decimal(360)

    if convention == DayCountConvention.THIRTY_E_360:
        d1 = 30 if start.day == 31 else start.day
        d2 = 30 if end.day == 31 else end.day
        days = 360 * (end.year - start.year) + 30 * (end.month - start.month) + (d2 - d1)
        return Decimal(days) / Decimal(360)

    if convention == DayCountConvention.ACT_ACT_ISDA:
        if start.year == end.year:
            denom = 366 if calendar.isleap(start.year) else 365
            return Decimal((end - start).days) / Decimal(denom)

        first_year_end = date(start.year + 1, 1, 1)
        first_denom = 366 if calendar.isleap(start.year) else 365
        first_frac = Decimal((first_year_end - start).days) / Decimal(first_denom)

        full_years = Decimal(end.year - start.year - 1)

        last_year_start = date(end.year, 1, 1)
        last_denom = 366 if calendar.isleap(end.year) else 365
        last_frac = Decimal((end - last_year_start).days) / Decimal(last_denom)

        return first_frac + full_years + last_frac

    raise ValueError(f"Unsupported day-count convention: {convention}")