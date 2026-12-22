"""Download raw market prices and FRED observations from public sources."""

from __future__ import annotations

import argparse
import os
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd
import yaml

PRICE_FIELDS = ("Open", "High", "Low", "Close", "Adj Close", "Volume")


def _parse_date(value: Any, field_name: str) -> date:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be an ISO date (YYYY-MM-DD).") from exc


def validate_config(
    config: Mapping[str, Any], today: date | None = None
) -> tuple[date, date, list[str], list[str]]:
    """Validate settings and return start, exclusive end, tickers, and FRED series."""
    data = config.get("data")
    if not isinstance(data, Mapping):
        raise ValueError("config.yaml must contain a 'data' mapping.")

    start = _parse_date(data.get("start_date"), "data.start_date")
    end_value = data.get("end_date")
    end_exclusive = (
        _parse_date(end_value, "data.end_date")
        if end_value is not None
        else (today or date.today())
    )
    if end_exclusive <= start:
        raise ValueError("data.end_date must be later than data.start_date.")

    try:
        min_end = start.replace(year=start.year + 8)
    except ValueError:
        min_end = start.replace(month=2, day=28, year=start.year + 8)
    if end_exclusive < min_end:
        raise ValueError("The configured date range must cover at least 8 years.")

    universe = data.get("universe")
    if not isinstance(universe, list) or not 8 <= len(universe) <= 15:
        raise ValueError("data.universe must contain 8 to 15 equity tickers.")
    if any(not isinstance(ticker, str) or not ticker.strip() for ticker in universe):
        raise ValueError("Every equity ticker must be a non-empty string.")
    tickers = [ticker.strip() for ticker in universe]
    if len(set(tickers)) != len(tickers):
        raise ValueError("data.universe must not contain duplicate tickers.")

    benchmark = data.get("benchmark")
    volatility_index = data.get("volatility_index")
    if not isinstance(benchmark, str) or not benchmark.strip():
        raise ValueError("data.benchmark must be a non-empty ticker.")
    if not isinstance(volatility_index, str) or not volatility_index.strip():
        raise ValueError("data.volatility_index must be a non-empty ticker.")
    if benchmark in tickers or volatility_index in tickers:
        raise ValueError("The benchmark and VIX must not be included as equities.")

    macro_series = data.get("macro_series")
    if not isinstance(macro_series, list) or not macro_series:
        raise ValueError("data.macro_series must contain at least one FRED series.")
    if any(not isinstance(series, str) or not series.strip() for series in macro_series):
        raise ValueError("Every FRED series name must be a non-empty string.")
    if len(set(macro_series)) != len(macro_series):
        raise ValueError("data.macro_series must not contain duplicate series.")

    return start, end_exclusive, tickers + [benchmark, volatility_index], macro_series


def load_config(path: Path) -> dict[str, Any]:
    """Load YAML settings and reject invalid configuration before network access."""
    with path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)
    if not isinstance(config, dict):
        raise ValueError("The configuration file must contain a YAML mapping.")
    validate_config(config)
    return config


def normalize_prices(
    downloaded: pd.DataFrame,
    tickers: Sequence[str],
    close_only_symbols: Sequence[str] = (),
) -> pd.DataFrame:
    """Convert yfinance columns into a tidy table.

    For price indices with no vendor-adjusted series, Close is equivalent to
    adjusted close because the index has no dividend or split adjustments.
    """
    if downloaded.empty:
        raise ValueError("Yahoo Finance returned no price rows.")

    close_only = set(close_only_symbols)
    frames: list[pd.DataFrame] = []
    if isinstance(downloaded.columns, pd.MultiIndex):
        for ticker in tickers:
            fields: dict[str, pd.Series] = {}
            for column in downloaded.columns:
                parts = [str(part) for part in column]
                if ticker not in parts:
                    continue
                field_matches = [part for part in parts if part in PRICE_FIELDS]
                if len(field_matches) == 1:
                    fields[field_matches[0]] = downloaded[column]
            missing = set(PRICE_FIELDS) - fields.keys()
            if (
                ticker in close_only
                and "Adj Close" in missing
                and "Close" in fields
            ):
                missing.remove("Adj Close")
                fields["Adj Close"] = fields["Close"]
            if missing:
                raise ValueError(
                    f"Yahoo Finance response for {ticker} is missing: "
                    f"{', '.join(sorted(missing))}."
                )
            frame = pd.DataFrame(fields, index=downloaded.index)
            frame["ticker"] = ticker
            frames.append(frame)
    else:
        if len(tickers) != 1:
            raise ValueError(
                "Yahoo Finance returned single-ticker columns for a multi-ticker "
                "request."
            )
        missing = set(PRICE_FIELDS) - set(downloaded.columns)
        if (
            tickers[0] in close_only
            and "Adj Close" in missing
            and "Close" in downloaded.columns
        ):
            missing.remove("Adj Close")
        if missing:
            raise ValueError(
                f"Yahoo Finance response is missing: {', '.join(sorted(missing))}."
            )
        available_fields = [field for field in PRICE_FIELDS if field in downloaded]
        frame = downloaded.loc[:, available_fields].copy()
        if "Adj Close" not in frame.columns:
            frame["Adj Close"] = frame["Close"]
        frame["ticker"] = tickers[0]
        frames.append(frame)

    prices = pd.concat(frames)
    prices.index = pd.to_datetime(prices.index, utc=True).tz_convert(None).normalize()
    prices.index.name = "date"
    return prices.reset_index().loc[:, ["date", "ticker", *PRICE_FIELDS]]


def normalize_macro(observations: pd.DataFrame) -> pd.DataFrame:
    """Convert a wide FRED response into date/series/value rows."""
    if observations.empty:
        raise ValueError("FRED returned no macroeconomic observations.")
    wide = observations.reset_index()
    date_column = wide.columns[0]
    wide = wide.rename(columns={date_column: "date"})
    macro = wide.melt(
        id_vars="date", var_name="series", value_name="value"
    )
    macro["date"] = pd.to_datetime(macro["date"]).dt.tz_localize(None)
    return macro.loc[:, ["date", "series", "value"]].sort_values(
        ["series", "date"], ignore_index=True
    )


def download_prices(
    tickers: Sequence[str],
    start: date,
    end_exclusive: date,
    close_only_symbols: Sequence[str] = (),
) -> pd.DataFrame:
    """Fetch unadjusted OHLCV plus adjusted close; do not clean or impute raw rows."""
    import yfinance as yf

    downloaded = yf.download(
        list(tickers),
        start=start.isoformat(),
        end=end_exclusive.isoformat(),
        auto_adjust=False,
        actions=False,
        group_by="column",
        progress=False,
        threads=False,
        multi_level_index=True,
    )
    return normalize_prices(downloaded, tickers, close_only_symbols)


def download_macro(
    series: Sequence[str], start: date, end_exclusive: date
) -> pd.DataFrame:
    """Fetch FRED observations; the endpoint dates are observation dates, not release dates."""
    from pandas_datareader import data as web

    observations = web.DataReader(
        list(series), "fred", start, end_exclusive - timedelta(days=1)
    )
    return normalize_macro(observations)


def _write_parquet_atomic(frame: pd.DataFrame, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=destination.parent, suffix=".parquet", delete=False
        ) as temp_file:
            temp_path = Path(temp_file.name)
        frame.to_parquet(temp_path, index=False, engine="pyarrow")
        os.replace(temp_path, destination)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def run_ingestion(config_path: Path) -> tuple[Path, Path, int, int]:
    """Download and save raw prices and FRED observations using config.yaml."""
    config = load_config(config_path)
    start, end_exclusive, tickers, macro_series = validate_config(config)
    raw_dir = config_path.resolve().parent / config["data"].get("raw_dir", "data/raw")

    context_symbols = [
        config["data"]["benchmark"],
        config["data"]["volatility_index"],
    ]
    prices = download_prices(
        tickers, start, end_exclusive, close_only_symbols=context_symbols
    )
    macro = download_macro(macro_series, start, end_exclusive)
    prices_path = raw_dir / "prices.parquet"
    macro_path = raw_dir / "macro.parquet"
    _write_parquet_atomic(prices, prices_path)
    _write_parquet_atomic(macro, macro_path)
    return prices_path, macro_path, len(prices), len(macro)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "config.yaml",
        help="Path to project YAML configuration (default: ./config.yaml).",
    )
    args = parser.parse_args()
    config = load_config(args.config)
    start, end_exclusive, tickers, macro_series = validate_config(config)
    print(
        f"Downloading {len(tickers) - 2} equities, benchmark, and VIX "
        f"plus {len(macro_series)} FRED series "
        f"from {start.isoformat()} through {end_exclusive.isoformat()} "
        "(end date exclusive)."
    )
    prices_path, macro_path, price_rows, macro_rows = run_ingestion(args.config)
    downloaded_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(f"Saved {price_rows:,} price rows to {prices_path}")
    print(f"Saved {macro_rows:,} macro observations to {macro_path}")
    print(f"Completed at {downloaded_at}")


if __name__ == "__main__":
    main()
