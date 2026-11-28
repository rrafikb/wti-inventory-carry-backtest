"""Reproduce the in-sample results, bootstrap and the one-shot holdout.

Usage:
    export EIA_API_KEY=your_key      # free from https://www.eia.gov/opendata/
    python scripts/run_backtest.py   # downloads data once into data/, then reads the cache
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wtibt import backtest as bt
from wtibt.data import load_futures, load_weekly_inventories
from wtibt.futures import rolled_returns
from wtibt.signals import strategy_positions, weekly_table

COST = 0.0005                      # 0.05% per entry, exit and roll
IN_SAMPLE = ("1990", "2021")
HOLDOUT = ("2022", None)           # run once; Jan 2022 to Mar 2024
FIG_DIR = Path(__file__).resolve().parent.parent / "figures"


def main() -> None:
    rolled = rolled_returns(load_futures())
    table = weekly_table(load_weekly_inventories(), rolled)
    cols = ["fwd_return", "carry", "surprise"]

    period = table.loc[IN_SAMPLE[0]:IN_SAMPLE[1]].dropna(subset=cols)
    positions = strategy_positions(period)
    returns = {k: bt.backtest(p, period["fwd_return"], period["rolls_in_week"], COST)
               for k, p in positions.items()}
    bench = bt.buy_and_hold(period["fwd_return"], period["rolls_in_week"], COST)

    print("===== In-sample 1990-2021, after 0.05% costs =====")
    card = {k: bt.scorecard(returns[k], positions[k]) for k in positions}
    card["Buy-and-hold"] = bt.scorecard(bench)
    print(pd.DataFrame(card).round(2).to_string())

    print("\nCost sensitivity (Sharpe):")
    for c in (0, 0.0005, 0.001, 0.002):
        row = {k: bt.sharpe(bt.backtest(p, period["fwd_return"], period["rolls_in_week"], c))
               for k, p in positions.items()}
        print(f"  {c * 100:.2f}% per trade: " + ", ".join(f"{k} = {v:.2f}" for k, v in row.items()))

    print("\nBlock bootstrap, Sharpe difference vs buy-and-hold:")
    for k, r in returns.items():
        p, ci = bt.block_bootstrap_sharpe_diff(r, bench)
        print(f"  {k}: diff = {bt.sharpe(r) - bt.sharpe(bench):.2f}, "
              f"95% CI [{ci[0]:.2f}, {ci[1]:.2f}], p = {p:.3f}")

    hold = table.loc[HOLDOUT[0]:].dropna(subset=cols)
    pos_h = strategy_positions(hold)["B: carry + inventory"]
    r_h = bt.backtest(pos_h, hold["fwd_return"], hold["rolls_in_week"], COST)
    bench_h = bt.buy_and_hold(hold["fwd_return"], hold["rolls_in_week"], COST)
    print(f"\n===== HOLDOUT {hold.index[0].date()} to {hold.index[-1].date()} =====")
    print(pd.DataFrame({"B: carry + inventory": bt.scorecard(r_h, pos_h),
                        "Buy-and-hold": bt.scorecard(bench_h)}).round(2).to_string())

    plot_equity(pd.concat([returns["B: carry + inventory"], r_h]),
                pd.concat([bench, bench_h]), hold.index[0])


def plot_equity(strategy: pd.Series, bench: pd.Series, holdout_start: pd.Timestamp) -> None:
    FIG_DIR.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.plot((1 + strategy).cumprod(), lw=1.1, label="B: carry + inventory (after costs)")
    ax.plot((1 + bench).cumprod(), lw=0.9, alpha=0.7, label="Buy-and-hold (rolled)")
    ax.axvspan(holdout_start, strategy.index[-1], color="grey", alpha=0.15, label="Locked holdout")
    ax.set_yscale("log")
    ax.set_ylabel("Growth of $1 (log scale)")
    ax.set_title("WTI carry + inventory strategy vs buy-and-hold, 1990-2024")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "equity_curve.png", dpi=150)
    print(f"\nSaved {FIG_DIR / 'equity_curve.png'}")


if __name__ == "__main__":
    main()
