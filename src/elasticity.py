from dataclasses import dataclass
from datetime import date

from src.models import BondSpec
from src.pricer import dirty_price_from_ytm
from src.schedule import generate_schedule


@dataclass(frozen=True)
class DemandPoint:
    yield_shock_bps: int
    price: float
    demand_qty: float
    total_notional: float
    arc_elasticity: float | None


def constant_elasticity_demand(
    price: float,
    base_price: float,
    base_qty: float,
    elasticity: float,
) -> float:
    """Compute demanded quantity Q(P) = Q0 * (P / P0)^Ed."""
    if price <= 0 or base_price <= 0:
        raise ValueError("Prices must be strictly positive")
    return base_qty * ((price / base_price) ** elasticity)


def arc_price_elasticity(p1: float, q1: float, p2: float, q2: float) -> float:
    """Compute midpoint arc price elasticity of demand between two points."""
    dp = p2 - p1
    if dp == 0:
        return 0.0
    pct_q = (q2 - q1) / (0.5 * (q1 + q2))
    pct_p = dp / (0.5 * (p1 + p2))
    return pct_q / pct_p


def analyze_demand_sensitivity(
    bond: BondSpec,
    base_ytm: float,
    settlement_date: date,
    base_qty: float = 1000.0,
    elasticity: float = -1.5,
    shocks_bps: tuple[int, ...] = (-50, -25, 0, 25, 50),
) -> list[DemandPoint]:
    """Evaluate price, demand quantity, and elasticity across yield shocks."""
    schedule = generate_schedule(bond)
    base_price = dirty_price_from_ytm(bond, schedule, base_ytm, settlement_date)

    results: list[DemandPoint] = []
    for bps in shocks_bps:
        shocked_ytm = base_ytm + (bps / 10_000.0)
        p = dirty_price_from_ytm(bond, schedule, shocked_ytm, settlement_date)
        q = constant_elasticity_demand(p, base_price, base_qty, elasticity)
        arc_ed = None if bps == 0 else arc_price_elasticity(base_price, base_qty, p, q)
        results.append(
            DemandPoint(
                yield_shock_bps=bps,
                price=p,
                demand_qty=q,
                total_notional=p * q,
                arc_elasticity=arc_ed,
            )
        )
    return results