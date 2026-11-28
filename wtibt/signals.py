"""Inventory surprise and the weekly, point-in-time signal table."""
from __future__ import annotations

import numpy as np
import pandas as pd

RELEASE_LAG_DAYS = 5   # week ends Friday; EIA releases the following Wednesday
NORM_YEARS = 5         # seasonal norm = mean change in the same ISO week over the previous 5 years


def inventory_surprise(stocks: pd.Series, norm_years: int = NORM_YEARS) -> pd.DataFrame:
    """Weekly change in stocks minus its seasonal norm.

    The norm for ISO week w of year y uses only years y-norm_years .. y-1, so it never
    contains information from the current year. Negative surprise = bigger draw than usual.
    """
    df = pd.DataFrame({"stocks": stocks})
    df["change"] = df["stocks"].diff()
    iso = df.index.isocalendar()
    df["year"] = iso.year.astype(int).values
    df["week"] = iso.week.astype(int).values
    pivot = df.pivot_table(index="year", columns="week", values="change")
    norm = pivot.shift(1).rolling(norm_years, min_periods=norm_years).mean()
    df["norm"] = [norm.at[y, w] if (y in norm.index and w in norm.columns) else np.nan
                  for y, w in zip(df["year"], df["week"])]
    df["surprise"] = df["change"] - df["norm"]
    return df


def weekly_table(inventories: pd.DataFrame, rolled: pd.DataFrame,
                 trend_weeks=(4, 13, 52)) -> pd.DataFrame:
    """One row per EIA week, aligned to prices with no look-ahead.

    entry_date is the first futures close on or after the release date; signals are known
    by then. fwd_return is the rolled return from this entry to the next week's entry.
    """
    df = inventory_surprise(inventories["stocks"])
    df["release"] = df.index + pd.Timedelta(days=RELEASE_LAG_DAYS)

    prices = rolled["index"]
    pos = prices.index.searchsorted(df["release"])
    keep = (pos > 0) & (pos < len(prices))
    df, pos = df[keep].copy(), pos[keep]

    df["entry_date"] = prices.index[pos]
    df["entry_price"] = prices.values[pos]
    df["prev_price"] = prices.values[pos - 1]
    df["carry"] = rolled["carry"].values[pos]
    df["fwd_return"] = df["entry_price"].shift(-1) / df["entry_price"] - 1
    df["release_day_return"] = df["entry_price"] / df["prev_price"] - 1
    for w in trend_weeks:
        df[f"trend_{w}"] = df["entry_price"] / df["entry_price"].shift(w) - 1

    roll_dates = rolled.index[rolled["roll"].values]
    next_entry = df["entry_date"].shift(-1)
    df["rolls_in_week"] = [
        int(((roll_dates > a) & (roll_dates <= b)).sum()) if pd.notna(b) else 0
        for a, b in zip(df["entry_date"], next_entry)
    ]
    return df


def strategy_positions(df: pd.DataFrame) -> dict[str, pd.Series]:
    """The two strategies declared before testing (1 = long at Wednesday close, 0 = flat)."""
    return {
        "A: pure carry": (df["carry"] > 0).astype(int),
        "B: carry + inventory": ((df["carry"] > 0) & (df["surprise"] <= 0)).astype(int),
    }
