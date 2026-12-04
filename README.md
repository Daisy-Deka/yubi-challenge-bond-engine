# Yubi Challenge — Problem 1: High-Precision Bond Pricing Engine

## Architecture
`BondSpec + YieldCurve` → `schedule.py` (backward schedule + BDC) → `day_count.py` (`Decimal` DCF) → `pricer.py` (dirty/clean price, bisection YTM, finite-diff Greeks) → `elasticity.py` (demand sensitivity).

## One-Command Execution
Using Make:
```bash
make run
```

Using Docker:
```bash
docker build -t yubi-bond-engine . && docker run --rm yubi-bond-engine
```

Using Python directly:
```bash
pytest -v && python -m src.main
```