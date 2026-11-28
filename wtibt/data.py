"""Download EIA data, with a local CSV cache so results are reproducible offline."""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import requests

EIA_URL = "https://api.eia.gov/v2/seriesid/PET.{series_id}.{freq}"

WEEKLY_SERIES = {
    "stocks": "WCESTUS1",    # US commercial crude stocks excl. SPR (thousand barrels)
    "imports": "WCRIMUS2",   # crude imports (thousand barrels/day)
    "exports": "WCREXUS2",   # crude exports (thousand barrels/day)
    "refinery": "WCRRIUS2",  # refinery crude inputs (thousand barrels/day)
}
FUTURES_SERIES = {"c1": "RCLC1", "c2": "RCLC2"}  # NYMEX WTI contracts 1 and 2 (daily)

CACHE_DIR = Path(__file__).resolve().parent.parent / "data"
PAGE_SIZE = 5000  # EIA API returns at most 5,000 rows per request


def _api_key(api_key: str | None) -> str:
    key = api_key or os.environ.get("EIA_API_KEY")
    if not key:
        raise RuntimeError(
            "No EIA API key. Get a free key at https://www.eia.gov/opendata/ "
            "and set the EIA_API_KEY environment variable."
        )
    return key


def fetch_series(series_id: str, freq: str, api_key: str | None = None,
                 start: str | None = None) -> pd.Series:
    """Fetch one EIA series as a date-indexed float Series, paging through the API."""
    key = _api_key(api_key)
    url = EIA_URL.format(series_id=series_id, freq=freq)
    rows, offset = [], 0
    while True:
        params = {"api_key": key, "offset": offset, "length": PAGE_SIZE}
        if start:
            params["start"] = start
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        batch = resp.json()["response"]["data"]
        rows += batch
        if len(batch) < PAGE_SIZE:
            break
        offset += PAGE_SIZE
    frame = pd.DataFrame(rows).drop_duplicates("period")
    series = pd.Series(pd.to_numeric(frame["value"], errors="coerce").values,
                       index=pd.to_datetime(frame["period"]), name=series_id)
    return series.sort_index()


def _cached(name: str, builder, refresh: bool) -> pd.DataFrame:
    path = CACHE_DIR / f"{name}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col=0, parse_dates=True)
    frame = builder()
    CACHE_DIR.mkdir(exist_ok=True)
    frame.to_csv(path)
    return frame


def load_weekly_inventories(api_key: str | None = None, refresh: bool = False) -> pd.DataFrame:
    """Weekly EIA inventory and flow series (index = week-ending Friday)."""
    return _cached("eia_weekly", lambda: pd.DataFrame(
        {name: fetch_series(sid, "W", api_key) for name, sid in WEEKLY_SERIES.items()}), refresh)


def load_futures(api_key: str | None = None, refresh: bool = False,
                 start: str = "1983-01-01") -> pd.DataFrame:
    """Daily settlement prices for WTI contracts 1 and 2 (EIA stopped publishing in April 2024)."""
    return _cached("wti_futures", lambda: pd.DataFrame(
        {name: fetch_series(sid, "D", api_key, start) for name, sid in FUTURES_SERIES.items()}
    ).dropna(), refresh)
