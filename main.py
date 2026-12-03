import argparse

import numpy as np
import matplotlib.pyplot as plt
from utils import (
    make_rng,
    simulate_gbm_paths,
    monte_carlo_price_with_error,
    black_scholes,
    compute_greeks,
)

parser = argparse.ArgumentParser(description="Monte Carlo options pricing simulator")
parser.add_argument("--seed", type=int, default=None,
                    help="integer seed for a reproducible run (default: random)")
parser.add_argument("--no-plot", action="store_true",
                    help="print results only, skip the chart")
args = parser.parse_args()
rng = make_rng(args.seed)


# ── 1. User Input With Defaults ──────────────────────────────────────────────

def get_input(prompt, default):
    """Prompt the user; return *default* on empty or invalid input."""
    try:
        value = input(prompt)
        if value.strip() == "":
            return default
        return type(default)(value)
    except (ValueError, EOFError):
        return default


S0    = get_input("Stock Price       (S0)    [100.0] : ", 100.0)
K     = get_input("Strike Price      (K)     [100.0] : ", 100.0)
sigma = get_input("Volatility        (sigma) [0.20]  : ", 0.20)
r     = get_input("Risk-Free Rate    (r)     [0.05]  : ", 0.05)
T     = get_input("Time to Maturity  (T)     [1.0]   : ", 1.0)
steps = get_input("Number of Time Steps      [252]   : ", 252)
n_sim = get_input("Number of Simulations     [10000] : ", 10000)

# ── 2. Simulation ────────────────────────────────────────────────────────────

t, paths = simulate_gbm_paths(S0, r, sigma, T, steps, n_sim, rng=rng)

# ── 3. Pricing ───────────────────────────────────────────────────────────────

mc = monte_carlo_price_with_error(paths, K, r, T)
mc_call, mc_put = mc["call"]["price"], mc["put"]["price"]
bs_call, bs_put = black_scholes(S0, K, r, sigma, T)

diff_call = mc_call - bs_call
diff_put  = mc_put  - bs_put

# ── 4. Greeks ────────────────────────────────────────────────────────────────

greeks = compute_greeks(S0, K, r, sigma, T)

# ── 5. Console Output ────────────────────────────────────────────────────────

print()
print("=" * 60)
print("Option Price Comparison:")
print(f"{'Method':>15s}    {'Call Price':>10s}    {'Put Price':>10s}")
print(f"{'Monte Carlo':>15s}    {mc_call:>10.6f}    {mc_put:>10.6f}")
print(f"{'Black-Scholes':>15s}    {bs_call:>10.6f}    {bs_put:>10.6f}")
print()
print(f"  Call Price Difference (MC - BS): {diff_call:.4f}")
print(f"  Put Price Difference  (MC - BS): {diff_put:.4f}")
print()
print(f"  Call std error: {mc['call']['stderr']:.4f}   "
      f"95% CI: [{mc['call']['ci95'][0]:.4f}, {mc['call']['ci95'][1]:.4f}]")
print(f"  Put  std error: {mc['put']['stderr']:.4f}   "
      f"95% CI: [{mc['put']['ci95'][0]:.4f}, {mc['put']['ci95'][1]:.4f}]")
print("  (a single run's MC-BS gap is noise of about this size; "
      "see validate.py for the error over many runs)")
print("=" * 60)
print("Options Greeks (Black-Scholes):")
print(f"    Delta  (Call):  {greeks['delta_call']:.4f}")
print(f"    Delta  (Put):   {greeks['delta_put']:.4f}")
print(f"    Gamma:          {greeks['gamma']:.4f}")
print(f"    Vega:           {greeks['vega']:.4f}")
print(f"    Theta  (Call):  {greeks['theta_call']:.4f}  (per day)")
print(f"    Theta  (Put):   {greeks['theta_put']:.4f}  (per day)")
print(f"    Rho    (Call):  {greeks['rho_call']:.4f}")
print(f"    Rho    (Put):   {greeks['rho_put']:.4f}")
print("=" * 60)

# ── 6. Visualization ────────────────────────────────────────────────────────

if args.no_plot:
    raise SystemExit(0)

plt.style.use("dark_background")

fig, ax = plt.subplots(figsize=(12, 7))
ax.set_title("Monte Carlo Stock Price Simulation", fontsize=16, color="white")
ax.set_xlabel("Time (years)")
ax.set_ylabel("Stock Price")

# Plot 50 random sample paths
sample_idx = rng.choice(paths.shape[0], size=min(50, paths.shape[0]), replace=False)
for idx in sample_idx:
    ax.plot(t, paths[idx], linewidth=0.8, alpha=0.4)

# Horizontal reference lines
ax.axhline(S0, color="white",  linewidth=1, linestyle="--", label=f"S0 = {S0}")
ax.axhline(K,  color="yellow", linewidth=1, linestyle="--", label=f"Strike K = {K}")

# ── Top-left annotation box: parameters ─────────────────────────────────────
params_text = (
    f"Strike: {K}\n"
    f"Volatility: {sigma}\n"
    f"Risk-free rate: {r}\n"
    f"T: {T}"
)
ax.text(
    0.02, 0.97, params_text,
    transform=ax.transAxes, fontsize=10, verticalalignment="top",
    fontfamily="monospace", color="black",
    bbox=dict(boxstyle="round,pad=0.4", facecolor="white", edgecolor="black"),
)

# ── Top-right annotation box: MC vs BS prices ───────────────────────────────
price_text = (
    f"MC Call:  {mc_call:.4f}\n"
    f"BS Call:  {bs_call:.4f}\n"
    f"Diff:     {diff_call:.4f}\n"
    f"\n"
    f"MC Put:   {mc_put:.4f}\n"
    f"BS Put:   {bs_put:.4f}\n"
    f"Diff:     {diff_put:.4f}"
)
ax.text(
    0.98, 0.97, price_text,
    transform=ax.transAxes, fontsize=10, verticalalignment="top",
    horizontalalignment="right", fontfamily="monospace", color="black",
    bbox=dict(boxstyle="round,pad=0.4", facecolor="white", edgecolor="black"),
)

# ── Bottom-right annotation box: Greeks ──────────────────────────────────────
greeks_text = (
    f"Greeks:\n"
    f"\u0394 Call={greeks['delta_call']:.4f}  \u0394 Put={greeks['delta_put']:.4f}\n"
    f"\u0393={greeks['gamma']:.4f}  \u03BD={greeks['vega']:.4f}\n"
    f"\u0398 Call={greeks['theta_call']:.4f}  \u0398 Put={greeks['theta_put']:.4f}\n"
    f"\u03C1 Call={greeks['rho_call']:.4f}  \u03C1 Put={greeks['rho_put']:.4f}"
)
ax.text(
    0.50, 0.97, greeks_text,
    transform=ax.transAxes, fontsize=8, verticalalignment="top",
    horizontalalignment="right", fontfamily="monospace", color="cyan",
    bbox=dict(boxstyle="round,pad=0.4", facecolor="#1a1a2e", edgecolor="cyan"),
)

ax.legend(loc="lower right")

plt.tight_layout()
plt.show()
