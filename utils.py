import numpy as np
from scipy.stats import norm


def make_rng(seed=None):
    """Return a numpy Generator. Pass an int seed for reproducible runs."""
    return np.random.default_rng(seed)


def simulate_gbm_paths(S0, r, sigma, T, steps, n_paths, rng=None):
    if rng is None:
        rng = make_rng()
    dt = T / steps
    t = np.linspace(0, T, steps + 1)

    # Vectorised: generate all random increments at once
    Z = rng.standard_normal((n_paths, steps))
    drift = (r - 0.5 * sigma ** 2) * dt
    diffusion = sigma * np.sqrt(dt) * Z

    # Cumulative sum of log-returns → exponentiate
    log_returns = drift + diffusion
    log_paths = np.cumsum(log_returns, axis=1)

    paths = np.zeros((n_paths, steps + 1))
    paths[:, 0] = S0
    paths[:, 1:] = S0 * np.exp(log_paths)

    return t, paths


def black_scholes(S0, K, r, sigma, T):
    d1 = (np.log(S0 / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)

    call_price = float(S0 * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2))
    put_price = float(K * np.exp(-r * T) * norm.cdf(-d2) - S0 * norm.cdf(-d1))

    return call_price, put_price


def monte_carlo_price(paths, K, r, T):
    S_T = paths[:, -1]
    call_payoff = np.maximum(S_T - K, 0)
    put_payoff = np.maximum(K - S_T, 0)

    discount = np.exp(-r * T)
    call_price = float(discount * np.mean(call_payoff))
    put_price = float(discount * np.mean(put_payoff))

    return call_price, put_price


def monte_carlo_price_with_error(paths, K, r, T):
    """Monte Carlo price plus its standard error and 95% confidence interval.

    The standard error is std(discounted payoff) / sqrt(N). A single run's
    difference from Black-Scholes is only meaningful relative to this number.
    """
    S_T = paths[:, -1]
    discount = np.exp(-r * T)
    n = len(S_T)
    result = {}
    for name, payoff in (
        ("call", np.maximum(S_T - K, 0)),
        ("put", np.maximum(K - S_T, 0)),
    ):
        discounted = discount * payoff
        price = float(np.mean(discounted))
        stderr = float(np.std(discounted, ddof=1) / np.sqrt(n))
        result[name] = {
            "price": price,
            "stderr": stderr,
            "ci95": (price - 1.96 * stderr, price + 1.96 * stderr),
        }
    return result


def compute_greeks(S0, K, r, sigma, T):
    sqrt_T = np.sqrt(T)
    d1 = (np.log(S0 / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * sqrt_T)
    d2 = d1 - sigma * sqrt_T

    nd1 = norm.pdf(d1)       # N'(d1)
    Nd1 = norm.cdf(d1)       # N(d1)
    Nd2 = norm.cdf(d2)       # N(d2)
    Nmd2 = norm.cdf(-d2)     # N(-d2)
    discount = np.exp(-r * T)

    # 1. delta - price sensitivity to a change in the stock price
    delta_call = Nd1
    delta_put = Nd1 - 1.0

    # 2. gamma - price sensitivity of delta to a change in the stock price
    gamma = nd1 / (S0 * sigma * sqrt_T)

    # 3. vega - price sensitivity to a 1% change in volatility
    vega = S0 * nd1 * sqrt_T / 100.0          

    # 4. theta - price sensitivity to the passage of time
    theta_call = (-(S0 * nd1 * sigma) / (2 * sqrt_T) - r * K * discount * Nd2) / 365.0
    theta_put = (-(S0 * nd1 * sigma) / (2 * sqrt_T) + r * K * discount * Nmd2) / 365.0

    # 5. rho - price sensitivity to a 1% change in the risk-free rate
    rho_call = K * T * discount * Nd2 / 100.0
    rho_put = -K * T * discount * Nmd2 / 100.0

    return {
        "delta_call": float(delta_call),
        "delta_put": float(delta_put),
        "gamma": float(gamma),
        "vega": float(vega),
        "theta_call": float(theta_call),
        "theta_put": float(theta_put),
        "rho_call": float(rho_call),
        "rho_put": float(rho_put),
    }
