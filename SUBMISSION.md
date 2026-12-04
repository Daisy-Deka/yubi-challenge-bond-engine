Submission Header: Problem 1 – High-Precision Bond Pricing Engine
Candidate Name: Daisy Deka
Institution & Roll Identifier: VIT Bhopal University , 23BHI10184
GitHub Repository Link: https://github.com/Daisy-Deka/yubi-challenge-bond-engine
Target Commit Hash: [Run `git rev-parse HEAD` after your final commit]

## 1. Problem Definition
Construct a deterministic, high-throughput fixed-income pricing engine supporting term-sheet conventions, day-count fractions, cash-flow schedules, risk sensitivities, and price elasticity of demand without floating-point drift.

## 2. Solution Approach with Use Case
- Parse immutable `BondSpec` term sheets and `YieldCurve` market data.
- Generate backward cash-flow schedules isolating front stubs and separating accrual dates from business-day-adjusted payment dates.
- Compute `Decimal` accrued interest, compensated-sum dirty/clean prices, bisection YTM, DV01, and demand elasticity Ed.
- **Trade-off:** Chose Python `Decimal` for monetary/day-count precision and `math.fsum` + bisection over raw `float` Newton-Raphson to guarantee convergence and zero rounding drift.

## 3. User Interface Design
CLI runner (`python -m src.main`) outputting tabular bond valuations, yield-shock demand sensitivity schedules, and p50/p95/p99 latency metrics.

## 4. System Architecture & Technical Approach
- `models.py`: Frozen dataclasses (`BondSpec`, `CashFlow`, `PricingResult`).
- `day_count.py`: Exact `Decimal` year fractions (`ACT/360`, `ACT/365F`, `30/360`, `30E/360`, `ACT/ACT ISDA`).
- `schedule.py`: Backward coupon stepping from maturity with month-end clamping and `Following`/`Modified Following`/`Preceding` roll rules.
- `pricer.py`: Continuous zero-curve discounting, bisection YTM solver (`tol=1e-11`), central-difference Modified Duration, Convexity, and DV01.
- `elasticity.py`: Constant-elasticity demand Q(P)=Q0*(P/P0)^Ed and midpoint arc elasticity.

## 5. Invariants, Concurrency & Edge Conditions
- **Invariants (`hypothesis`):** `Dirty == Clean + Accrued`, `Accrued == 0` on coupon dates, strict price-yield monotonicity, par bond identity (`Clean == Face` when `Coupon == YTM`), YTM round-trip accuracy (`1e-8` tolerance).
- **Edge cases:** Feb 29 leap-year maturities, zero-coupon bonds, short front stubs, negative yields.

## 6. Empirical Benchmarks & Performance Metrics
- **Environment:** Python 3.11, Windows/Docker (`python:3.11-slim`), 1,000-bond synthetic benchmark.
- **Results:** [Paste your exact Total time, bonds/sec, p50, p95, p99 from `python -m src.main` here].

## 7. Trade-Off Analysis & Scalability Limits
- **Trade-off:** Exact `Decimal` and pure-Python scheduling prioritize correctness and readability over SIMD speed.
- **10x Bottleneck:** Re-generating schedules and running Python loops per bond becomes CPU-bound at 10,000+ bonds/sec. **Remediation:** Pre-cache schedules by `(issue, maturity, freq, bdc)` and vectorize discounting/root-finding in Cython or NumPy/multiprocessing.

## 8. AI Assistance Audit Log (Mandatory)
- **Tools Used:** Gemini (architecture, scaffolding, test design).
- **Bug Caught & Fixed:** Naive `ACT/ACT` implementations often divide the entire multi-year span by `365.25`, breaking exact year-boundary parity. Diagnosed via leap-year invariant testing and fixed by splitting spans across calendar years and dividing each slice by `366` (leap) or `365` (non-leap).