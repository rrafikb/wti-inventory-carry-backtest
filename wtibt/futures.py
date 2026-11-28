"""NYMEX WTI expiry calendar and a roll-adjusted return series."""
from __future__ import annotations

import numpy as np
import pandas as pd

ROLL_DAYS_BEFORE_EXPIRY = 5


def nymex_expiries(trading_days: pd.DatetimeIndex) -> list[pd.Timestamp]:
    """Last trading day of each front-month contract.

    NYMEX rule: trading stops 3 business days before the 25th of the month,
    or 4 business days before if the 25th is not itself a business day.
    """
    trading_days = pd.DatetimeIndex(trading_days)
    expiries = []
    for (year, month), _ in pd.Series(0, index=trading_days).groupby(
            [trading_days.year, trading_days.month]):
        d25 = pd.Timestamp(year, month, 25)
        before = trading_days[trading_days < d25]
        if len(before) >= 4:
            expiries.append(before[-3] if d25 in trading_days else before[-4])
    return expiries


def rolled_returns(fut: pd.DataFrame, roll_days: int = ROLL_DAYS_BEFORE_EXPIRY) -> pd.DataFrame:
    """Daily returns a futures holder would actually earn.

    Hold contract 1 and switch to contract 2 ``roll_days`` trading days before expiry.
    After expiry, EIA's "contract 1" is the contract we already hold, so the return on the
    first day after expiry is c1[t] / c2[t-1] - 1. Rolling early also avoids the negative
    settlement of the May 2020 contract on 20 April 2020.

    Returns a copy of ``fut`` with added columns:
    ret    daily return of the contract actually held
    index  rolled price index starting at 100
    carry  c1 / c2 - 1 (> 0 means backwardation)
    roll   True on days the position is rolled into contract 2
    """
    out = fut[["c1", "c2"]].copy()
    dates = out.index
    n = len(dates)
    position = pd.Series(np.arange(n), index=dates)
    expiry_pos = position[nymex_expiries(dates)].values

    in_window = np.zeros(n, dtype=bool)   # days we hold contract 2
    switch = np.zeros(n, dtype=bool)      # first day after expiry
    roll = np.zeros(n, dtype=bool)
    for e in expiry_pos:
        start = max(e - roll_days, 0)
        in_window[start:e + 1] = True
        roll[start] = True
        if e + 1 < n:
            switch[e + 1] = True

    c1, c2 = out["c1"].values, out["c2"].values
    ret = np.full(n, np.nan)
    for t in range(1, n):
        if switch[t]:
            ret[t] = c1[t] / c2[t - 1] - 1
        elif in_window[t - 1]:
            ret[t] = c2[t] / c2[t - 1] - 1
        else:
            ret[t] = c1[t] / c1[t - 1] - 1

    out["ret"] = ret
    out["index"] = 100 * (1 + out["ret"].fillna(0)).cumprod()
    out["carry"] = out["c1"] / out["c2"] - 1
    out["roll"] = roll
    return out
