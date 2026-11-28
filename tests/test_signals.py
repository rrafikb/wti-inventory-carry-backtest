import numpy as np
import pandas as pd

from wtibt.futures import rolled_returns
from wtibt.signals import inventory_surprise, weekly_table


def _weekly_stocks(years=8, seed=0):
    idx = pd.date_range("2010-01-01", periods=52 * years, freq="W-FRI")
    rng = np.random.default_rng(seed)
    return pd.Series(1000 + rng.normal(0, 10, len(idx)).cumsum(), index=idx)


def test_seasonal_norm_uses_only_previous_years():
    stocks = _weekly_stocks()
    base = inventory_surprise(stocks)
    # Change the last year's data: no norm in that year or earlier may move
    last_year = base["year"].max()
    shocked = stocks.copy()
    shocked[base["year"].values == last_year] += np.linspace(0, 500, (base["year"] == last_year).sum())
    after = inventory_surprise(shocked)
    pd.testing.assert_series_equal(base["norm"], after["norm"])


def test_norm_needs_five_full_prior_years():
    df = inventory_surprise(_weekly_stocks())
    first_year = df["year"].min()
    assert df.loc[df["year"] < first_year + 5, "norm"].isna().all()


def test_entry_is_never_before_release():
    stocks = _weekly_stocks(years=3)
    days = pd.bdate_range(stocks.index[0], stocks.index[-1] + pd.Timedelta(days=14))
    fut = pd.DataFrame({"c1": 100.0, "c2": 100.0}, index=days)
    table = weekly_table(pd.DataFrame({"stocks": stocks}), rolled_returns(fut))
    assert (table["entry_date"] >= table["release"]).all()
    assert ((table["release"] - table.index).dt.days == 5).all()  # Friday -> Wednesday
