"""Measure how close Monte Carlo prices get to Black-Scholes over many runs.

A single simulation's MC-vs-BS gap is one random draw, so it says little on
its own. This script repeats the experiment with fixed seeds and reports:

  * mean |error| and RMSE of the MC price against Black-Scholes
  * the share of runs within a given absolute tolerance
  * how often the 95% confidence interval contains the Black-Scholes price
    (should be close to 95% if the standard-error estimate is right)

Usage:
    python validate.py                    # default table (a minute or so)
    python validate.py --quick            # fewer trials, a few seconds
    python validate.py --tolerance 0.03
"""
import argparse

import numpy as np

from utils import (
    make_rng,
    simulate_gbm_paths,
    monte_carlo_price_with_error,
    black_scholes,
)

S0, K, R, SIGMA, T = 100.0, 100.0, 0.05, 0.20, 1.0


def run_trials(n_paths, trials, steps, base_seed):
    bs_call, bs_put = black_scholes(S0, K, R, SIGMA, T)
    err = {"call": [], "put": []}
    stderr = {"call": [], "put": []}
    covered = {"call": 0, "put": 0}
    bs = {"call": bs_call, "put": bs_put}

    for i in range(trials):
        rng = make_rng(base_seed + i)
        _, paths = simulate_gbm_paths(S0, R, SIGMA, T, steps, n_paths, rng=rng)
        mc = monte_carlo_price_with_error(paths, K, R, T)
        for side in ("call", "put"):
            err[side].append(mc[side]["price"] - bs[side])
            stderr[side].append(mc[side]["stderr"])
            lo, hi = mc[side]["ci95"]
            covered[side] += int(lo <= bs[side] <= hi)

    return {s: (np.array(err[s]), np.array(stderr[s]), covered[s] / trials)
            for s in ("call", "put")}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steps", type=int, default=252)
    ap.add_argument("--tolerance", type=float, default=0.03,
                    help="absolute price error counted as 'within tolerance'")
    ap.add_argument("--seed", type=int, default=1000, help="first seed used")
    ap.add_argument("--quick", action="store_true", help="fewer trials")
    args = ap.parse_args()

    plan = [(1_000, 200), (10_000, 200), (50_000, 40)]
    if args.quick:
        plan = [(1_000, 40), (10_000, 40), (50_000, 8)]

    bs_call, bs_put = black_scholes(S0, K, R, SIGMA, T)
    print(f"Parameters: S0={S0} K={K} r={R} sigma={SIGMA} T={T} steps={args.steps}")
    print(f"Black-Scholes: call={bs_call:.4f} put={bs_put:.4f}")
    print(f"Tolerance: |MC - BS| < {args.tolerance}\n")

    header = (f"{'paths':>8} {'trials':>6} {'side':>5} {'mean|err|':>10} "
              f"{'RMSE':>8} {'mean SE':>8} {'in tol':>7} {'CI cover':>9}")
    print(header)
    print("-" * len(header))
    for n_paths, trials in plan:
        res = run_trials(n_paths, trials, args.steps, args.seed)
        for side in ("call", "put"):
            e, se, cover = res[side]
            in_tol = float(np.mean(np.abs(e) < args.tolerance))
            print(f"{n_paths:>8} {trials:>6} {side:>5} {np.mean(np.abs(e)):>10.4f} "
                  f"{np.sqrt(np.mean(e ** 2)):>8.4f} {np.mean(se):>8.4f} "
                  f"{in_tol:>7.0%} {cover:>9.0%}")
        print()


if __name__ == "__main__":
    main()
