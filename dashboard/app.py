"""Read-only dashboard for raw market and macro data from Step 1."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PRICES_PATH = PROJECT_ROOT / "data" / "raw" / "prices.parquet"
MACRO_PATH = PROJECT_ROOT / "data" / "raw" / "macro.parquet"
DISCLAIMER = "Educational use only, not financial advice."


@st.cache_data
def load_parquet(path: str) -> pd.DataFrame:
    """Load a saved Parquet dataset; the dashboard never downloads or trains."""
    return pd.read_parquet(path)


def _read_dataset(path: Path, required_columns: set[str]) -> pd.DataFrame | None:
    if not path.exists():
        st.error(f"Data file not found: {path}")
        st.code("python -m src.ingest")
        return None

    frame = load_parquet(str(path))
    missing_columns = required_columns - set(frame.columns)
    if missing_columns:
        raise ValueError(
            f"{path.name} is missing required columns: "
            f"{', '.join(sorted(missing_columns))}."
        )
    return frame


def _price_page(prices: pd.DataFrame) -> None:
    st.subheader("Market prices")
    tickers = sorted(prices["ticker"].dropna().unique().tolist())
    ticker = st.selectbox("Ticker", tickers)
    selected = prices.loc[prices["ticker"] == ticker].copy()
    selected["date"] = pd.to_datetime(selected["date"])

    valid_prices = selected.dropna(subset=["Adj Close"])
    if valid_prices.empty:
        st.warning("No adjusted-close observations are available for this ticker.")
        return

    start_date = valid_prices["date"].min().date()
    end_date = valid_prices["date"].max().date()
    chosen_dates = st.date_input(
        "Date range",
        value=(start_date, end_date),
        min_value=start_date,
        max_value=end_date,
    )
    if not isinstance(chosen_dates, (list, tuple)) or len(chosen_dates) != 2:
        st.info("Select both a start and end date to display the chart.")
        return

    chart_data = valid_prices.loc[
        valid_prices["date"].dt.date.between(chosen_dates[0], chosen_dates[1])
    ]
    if chart_data.empty:
        st.warning("There are no adjusted-close observations in this date range.")
        return

    fig = px.line(
        chart_data,
        x="date",
        y="Adj Close",
        title=f"{ticker} adjusted close",
        labels={"date": "Date", "Adj Close": "Adjusted close (USD)"},
    )
    fig.update_layout(hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)

    missing_count = int(selected["Adj Close"].isna().sum())
    if missing_count:
        st.caption(
            f"{missing_count:,} raw rows have no adjusted close. They are left "
            "visible in the table as missing; no values are invented."
        )
    st.dataframe(
        chart_data.sort_values("date", ascending=False),
        use_container_width=True,
        hide_index=True,
    )


def _macro_page(macro: pd.DataFrame) -> None:
    st.subheader("FRED macro observations")
    series_names = sorted(macro["series"].dropna().unique().tolist())
    series_name = st.selectbox("FRED series", series_names)
    observations = macro.loc[macro["series"] == series_name].copy()
    observations["date"] = pd.to_datetime(observations["date"])
    observations = observations.dropna(subset=["value"]).sort_values("date")
    if observations.empty:
        st.warning("No observations are available for this FRED series.")
        return

    fig = px.line(
        observations,
        x="date",
        y="value",
        title=f"{series_name} observations",
        labels={"date": "Observation date", "value": "Reported value"},
    )
    fig.update_layout(hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)
    st.warning(
        "These are observation dates, not necessarily publication dates. "
        "Do not interpret the chart as a point-in-time trading signal."
    )
    st.dataframe(
        observations.sort_values("date", ascending=False),
        use_container_width=True,
        hide_index=True,
    )


def main() -> None:
    st.set_page_config(
        page_title="Stock AI - Data Explorer",
        page_icon="📈",
        layout="wide",
    )
    st.title("Stock Market Data Explorer")
    st.sidebar.warning(DISCLAIMER)
    page = st.sidebar.radio("Page", ["Overview", "Market data", "Macro data"])

    if page == "Overview":
        st.write(
            "Browse the raw prices and FRED observations downloaded in Step 1. "
            "This early-stage dashboard displays data only; predictions, "
            "portfolio results, and recommendations are not available yet."
        )
        prices = _read_dataset(
            PRICES_PATH,
            {"date", "ticker", "Adj Close"},
        )
        macro = _read_dataset(MACRO_PATH, {"date", "series", "value"})
        if prices is None or macro is None:
            return

        price_dates = pd.to_datetime(prices["date"])
        macro_dates = pd.to_datetime(macro["date"])
        first, second, third = st.columns(3)
        first.metric("Market symbols", f"{prices['ticker'].nunique():,}")
        second.metric("Price rows", f"{len(prices):,}")
        third.metric("FRED series", f"{macro['series'].nunique():,}")
        st.caption(
            f"Price coverage: {price_dates.min().date()} to "
            f"{price_dates.max().date()} | Macro observation coverage: "
            f"{macro_dates.min().date()} to {macro_dates.max().date()}"
        )
        st.subheader("Available market symbols")
        st.write(", ".join(sorted(prices["ticker"].dropna().unique().tolist())))
        st.subheader("Available FRED series")
        st.write(", ".join(sorted(macro["series"].dropna().unique().tolist())))
        st.info(
            "These are uncleaned raw downloads. Missing prices and non-trading "
            "dates will be inspected in the next cleaning step."
        )
    elif page == "Market data":
        prices = _read_dataset(
            PRICES_PATH,
            {"date", "ticker", "Adj Close", "Open", "High", "Low", "Close", "Volume"},
        )
        if prices is not None:
            _price_page(prices)
    else:
        macro = _read_dataset(MACRO_PATH, {"date", "series", "value"})
        if macro is not None:
            _macro_page(macro)


if __name__ == "__main__":
    main()
