import numpy as np
import pandas as pd

from wtibt.futures import nymex_expiries, rolled_returns


def test_expiry_three_business_days_before_25th():
    # March 2023: the 25th is a Saturday, so it is not a business day -> 4 business days before
    days = pd.bdate_range("2023-03-01", "2023-03-31")
    assert nymex_expiries(days) == [pd.Timestamp("2023-03-21")]
    # January 2023: the 25th is a Wednesday (a business day) -> 3 business days before
    days = pd.bdate_range("2023-01-01", "2023-01-31")
    assert nymex_expiries(days) == [pd.Timestamp("2023-01-20")]


def test_roll_switch_return_uses_contract_we_held():
    days = pd.bdate_range("2023-01-02", "2023-01-31")
    fut = pd.DataFrame({"c1": 100.0, "c2": 102.0}, index=days)
    expiry = nymex_expiries(days)[0]
    after = days[days.get_loc(expiry) + 1]
    # After expiry the old contract 2 becomes contract 1 at an unchanged price: no jump
    fut.loc[after:, "c1"] = 102.0
    fut.loc[after:, "c2"] = 104.0
    out = rolled_returns(fut)
    assert abs(out.loc[after, "ret"]) < 1e-12
    # A naive c1/c1 return would wrongly show a +2% jump on the switch day
    assert fut.loc[after, "c1"] / fut["c1"].shift(1).loc[after] - 1 > 0.01


def test_roll_happens_five_trading_days_before_expiry():
    days = pd.bdate_range("2023-01-02", "2023-01-31")
    fut = pd.DataFrame({"c1": 100.0, "c2": 102.0}, index=days)
    out = rolled_returns(fut)
    expiry = nymex_expiries(days)[0]
    assert out.index[out["roll"]].tolist() == [days[days.get_loc(expiry) - 5]]


def test_carry_sign():
    days = pd.bdate_range("2023-01-02", periods=3)
    fut = pd.DataFrame({"c1": [101.0, 100.0, 99.0], "c2": [100.0, 100.0, 100.0]}, index=days)
    carry = rolled_returns(fut)["carry"].values
    assert carry[0] > 0 and carry[1] == 0 and carry[2] < 0
