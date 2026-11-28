import numpy as np
import pandas as pd

from wtibt.backtest import backtest, block_bootstrap_sharpe_diff, sharpe


def test_costs_charged_on_entries_exits_and_rolls():
    idx = pd.date_range("2020-01-01", periods=4, freq="W")
    pos = pd.Series([0, 1, 1, 0], index=idx)
    fwd = pd.Series(0.0, index=idx)
    rolls = pd.Series([0, 0, 1, 1], index=idx)  # roll in week 3 while long; week 4 is flat
    r = backtest(pos, fwd, rolls, cost=0.001)
    assert np.allclose(r.values, [0.0, -0.001, -0.001, -0.001])  # entry, roll, exit


def test_flat_weeks_earn_nothing():
    idx = pd.date_range("2020-01-01", periods=3, freq="W")
    r = backtest(pd.Series([0, 0, 0], index=idx), pd.Series([0.05, -0.02, 0.01], index=idx),
                 pd.Series(0, index=idx), cost=0.0)
    assert (r == 0).all()


def test_sharpe_annualisation():
    r = pd.Series([0.01, -0.01] * 26)
    assert sharpe(r) == 0
    r2 = pd.Series([0.02, 0.0] * 26)
    assert np.isclose(sharpe(r2), r2.mean() / r2.std() * np.sqrt(52))


def test_bootstrap_detects_clear_edge():
    rng = np.random.default_rng(1)
    bench = pd.Series(rng.normal(0, 0.02, 520))
    strat = bench + 0.004
    p, ci = block_bootstrap_sharpe_diff(strat, bench, n_boot=500)
    assert p < 0.05 and ci[0] > 0
