from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum


class DayCountConvention(str, Enum):
    ACT_360 = "ACT/360"
    ACT_365F = "ACT/365F"
    THIRTY_360_US = "30/360"
    THIRTY_E_360 = "30E/360"
    ACT_ACT_ISDA = "ACT/ACT"


class BusinessDayConvention(str, Enum):
    UNADJUSTED = "UNADJUSTED"
    FOLLOWING = "FOLLOWING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"
    PRECEDING = "PRECEDING"


class Frequency(int, Enum):
    ZERO = 0
    ANNUAL = 1
    SEMI_ANNUAL = 2
    QUARTERLY = 4
    MONTHLY = 12


@dataclass(frozen=True)
class BondSpec:
    bond_id: str
    face_value: Decimal
    coupon_rate: Decimal          # Annual rate as decimal, e.g. Decimal("0.06") for 6%
    frequency: Frequency
    issue_date: date
    maturity_date: date
    day_count: DayCountConvention = DayCountConvention.ACT_ACT_ISDA
    bdc: BusinessDayConvention = BusinessDayConvention.MODIFIED_FOLLOWING
    holidays: frozenset[date] = field(default_factory=frozenset)


@dataclass(frozen=True)
class CashFlow:
    accrual_start: date
    accrual_end: date
    payment_date: date
    amount: Decimal
    is_principal: bool = False


@dataclass(frozen=True)
class PricingResult:
    bond_id: str
    dirty_price: Decimal
    clean_price: Decimal
    accrued_interest: Decimal
    ytm: float
    modified_duration: float
    convexity: float
    dv01: float