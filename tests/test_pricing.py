import numpy as np
import pytest

from utils import (
    black_scholes,
    compute_greeks,
    make_rng,
    monte_carlo_price,
    monte_carlo_price_with_error,
    simulate_gbm_paths,
)

S0, K, R, SIGMA, T = 100.0, 100.0, 0.05, 0.20, 1.0


def _paths(n, seed, steps=52):
    return simulate_gbm_paths(S0, R, SIGMA, T, steps, n, rng=make_rng(seed))[1]


def _bs(s=S0, r=R, sig=SIGMA, t=T):
    return black_scholes(s, K, r, sig, t)


def test_black_scholes_known_value():
    # Textbook case: S=K=100, r=5%, sigma=20%, T=1 -> call ~10.4506, put ~5.5735
    call, put = _bs()
    assert call == pytest.approx(10.4506, abs=1e-3)
    assert put == pytest.approx(5.5735, abs=1e-3)


def test_put_call_parity():
    call, put = _bs()
    assert call - put == pytest.approx(S0 - K * np.exp(-R * T), abs=1e-9)


def test_same_seed_is_reproducible_and_different_seed_is_not():
    a = _paths(500, seed=7)
    b = _paths(500, seed=7)
    c = _paths(500, seed=8)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)


def test_paths_start_at_spot():
    assert np.all(_paths(100, seed=1)[:, 0] == S0)


def test_monte_carlo_matches_black_scholes_within_standard_error():
    bs_call, bs_put = _bs()
    mc = monte_carlo_price_with_error(_paths(50_000, seed=42), K, R, T)
    # Four standard errors: a fixed seed makes this deterministic, and a real
    # bias in the simulation would land far outside it.
    assert abs(mc["call"]["price"] - bs_call) < 4 * mc["call"]["stderr"]
    assert abs(mc["put"]["price"] - bs_put) < 4 * mc["put"]["stderr"]


def test_with_error_price_matches_plain_monte_carlo_price():
    paths = _paths(2_000, seed=3)
    call, put = monte_carlo_price(paths, K, R, T)
    mc = monte_carlo_price_with_error(paths, K, R, T)
    assert mc["call"]["price"] == pytest.approx(call)
    assert mc["put"]["price"] == pytest.approx(put)


def test_confidence_interval_brackets_price():
    mc = monte_carlo_price_with_error(_paths(5_000, seed=5), K, R, T)
    for side in ("call", "put"):
        lo, hi = mc[side]["ci95"]
        assert lo < mc[side]["price"] < hi


def test_standard_error_shrinks_like_inverse_sqrt_n():
    small = monte_carlo_price_with_error(_paths(2_000, seed=11), K, R, T)
    large = monte_carlo_price_with_error(_paths(32_000, seed=11), K, R, T)
    ratio = small["call"]["stderr"] / large["call"]["stderr"]
    assert ratio == pytest.approx(4.0, rel=0.15)  # sqrt(32000 / 2000) = 4


def test_greeks_match_finite_differences():
    g = compute_greeks(S0, K, R, SIGMA, T)

    # delta
    h = 1e-3
    up, dn = _bs(s=S0 + h), _bs(s=S0 - h)
    assert g["delta_call"] == pytest.approx((up[0] - dn[0]) / (2 * h), abs=1e-5)
    assert g["delta_put"] == pytest.approx((up[1] - dn[1]) / (2 * h), abs=1e-5)

    # gamma (second difference in the spot price)
    h = 1e-2
    gamma = (_bs(s=S0 + h)[0] - 2 * _bs()[0] + _bs(s=S0 - h)[0]) / h ** 2
    assert g["gamma"] == pytest.approx(gamma, abs=1e-4)

    # vega is reported per 1% vol move, rho per 1% rate move, theta per day
    h = 1e-5
    vega = (_bs(sig=SIGMA + h)[0] - _bs(sig=SIGMA - h)[0]) / (2 * h) / 100
    assert g["vega"] == pytest.approx(vega, abs=1e-5)

    for i, key in enumerate(("rho_call", "rho_put")):
        rho = (_bs(r=R + h)[i] - _bs(r=R - h)[i]) / (2 * h) / 100
        assert g[key] == pytest.approx(rho, abs=1e-5)

    # theta = -dPrice/dT, per calendar day
    for i, key in enumerate(("theta_call", "theta_put")):
        theta = -(_bs(t=T + h)[i] - _bs(t=T - h)[i]) / (2 * h) / 365
        assert g[key] == pytest.approx(theta, abs=1e-5)
