"""WTI inventory-surprise and carry backtest.

Modules
-------
data      Download and cache EIA weekly inventories and daily WTI futures prices.
futures   NYMEX expiry calendar and a roll-adjusted (continuous) return series.
signals   Seasonal inventory surprise and the weekly, point-in-time signal table.
backtest  Long/flat backtest with costs, performance scorecard and block bootstrap.
"""
__version__ = "1.0.0"
