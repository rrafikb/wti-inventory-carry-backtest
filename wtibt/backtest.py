"""Long/flat backtest with costs, performance statistics and a block bootstrap."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

WEEKS_PER_YEAR = 52


def sharpe(returns: pd.Series) -> float:
    """Annualised Sharpe ratio of weekly returns (zero risk-free rate)."""
    returns = pd.Series(returns)
    return float(returns.mean() / returns.std() * np.sqrt(WEEKS_PER_YEAR))


def backtest(position: pd.Series, fwd_return: pd.Series, rolls_in_week: pd.Series,
             cost: float) -> pd.Series:
    """Weekly strategy returns after costs.

    ``cost`` is charged on every entry, exit and futures roll made while in a position
    (e.g. 0.0005 = 0.05% per trade).
    """
    trades = position.diff().abs().fillna(position.iloc[0])
    rolls = position * rolls_in_week.loc[position.index]
    return position * fwd_return.loc[position.index] - cost * (trades + rolls)


def buy_and_hold(fwd_return: pd.Series, rolls_in_week: pd.Series, cost: float) -> pd.Series:
    """Always-long benchmark, which also pays roll costs."""
    return fwd_return - cost * rolls_in_week.loc[fwd_return.index]


def scorecard(returns: pd.Series, position: pd.Series | None = None) -> dict:
    wealth = (1 + returns).cumprod()
    drawdown = wealth / wealth.cummax() - 1
    under = (drawdown < 0).astype(int)
    longest = under.groupby((under == 0).cumsum()).cumsum().max()
    out = {
        "Sharpe": sharpe(returns),
        "Ann. return %": 100 * (wealth.iloc[-1] ** (WEEKS_PER_YEAR / len(returns)) - 1),
        "Ann. vol %": 100 * returns.std() * np.sqrt(WEEKS_PER_YEAR),
        "Max drawdown %": 100 * drawdown.min(),
        "Longest drawdown (weeks)": int(longest),
    }
    if position is not None:
        held = returns[position == 1]
        out["% weeks long"] = 100 * position.mean()
        out["Hit rate % (weeks long)"] = 100 * (held > 0).mean()
        out["Trades"] = int(position.diff().abs().sum())
    return out


def long_flat_test(signal: pd.Series, fwd_return: pd.Series) -> dict:
    """Welch t-test of next-week returns when signal > 0 vs signal <= 0, plus long/flat Sharpe."""
    d = pd.DataFrame({"signal": signal, "fwd": fwd_return}).dropna()
    on = (d["signal"] > 0).astype(int)
    t = stats.ttest_ind(d.loc[on == 1, "fwd"], d.loc[on == 0, "fwd"], equal_var=False).statistic
    return {"% long": 100 * on.mean(), "t-stat": float(t), "Sharpe": sharpe(on * d["fwd"])}


def block_bootstrap_sharpe_diff(strategy: pd.Series, benchmark: pd.Series, block: int = 26,
                                n_boot: int = 10_000, seed: int = 42):
    """Resample strategy and benchmark weeks jointly in blocks; test Sharpe(strategy) > Sharpe(benchmark).

    Blocks preserve regime persistence (backwardation/contango spells last months).
    Returns (one-sided p-value, two-sided 95% confidence interval).
    """
    rng = np.random.default_rng(seed)
    s, b = np.asarray(strategy), np.asarray(benchmark)
    n = len(s)
    n_blocks = int(np.ceil(n / block))
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        starts = rng.integers(0, n - block, n_blocks)
        ix = (starts[:, None] + np.arange(block)).ravel()[:n]
        diffs[i] = sharpe(s[ix]) - sharpe(b[ix])
    return float((diffs <= 0).mean()), np.percentile(diffs, [2.5, 97.5])
