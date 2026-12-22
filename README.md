# AI-Based Stock Market Prediction and Portfolio Optimization System

This project is being built in small, testable stages from the supplied PRD.
The first stage downloads raw market and macroeconomic observations; it does
not clean, fill, or model the data.

## Step 1: Download raw data

### Requirements

- Python 3.11
- Network access to Yahoo Finance and FRED

Create and activate a virtual environment, then install the pinned packages:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Run the downloader from the project root:

```powershell
python -m src.ingest
```

It downloads daily OHLCV and adjusted close for the 10 configured equities,
the S&P 500 benchmark, and VIX, plus the four configured FRED series.
Yahoo Finance's `end` date is exclusive; `end_date: null` uses today's date
and therefore asks for data only through the last completed calendar day.
Downloads are saved as:

- `data/raw/prices.parquet`: one row per ticker and date, with OHLCV and
  `Adj Close`.
- `data/raw/macro.parquet`: one row per FRED observation date and series.

If Yahoo Finance does not provide an adjusted-close field for the benchmark
or VIX, the downloader uses their close as the adjusted-close value; these
indices have no stock split or dividend adjustments. Equity rows still
require Yahoo Finance's adjusted-close field.

The raw files are not modified by later cleaning steps. The FRED endpoint
provides observation dates, which are not necessarily publication dates.
Do not expose a macro observation to a model until its actual release date;
the later feature pipeline must enforce this publication-time rule rather
than treating the observation date as a release date.
The combined Yahoo response may also contain dates present in one symbol's
calendar but not in the U.S. equity calendar (for example, VIX-only dates);
these rows can have missing stock prices and are intentionally left for the
Step 2 calendar-alignment and quality-reporting pipeline.

### Test

Run the network-free unit tests:

```powershell
python -m unittest discover -s tests -v
```

Expected: six tests pass, covering the eight-year/ticker configuration,
short-history rejection, Yahoo Finance normalization (including index
adjusted-close handling), tidy FRED reshaping, and rendering all dashboard
pages from the saved data.

## Browse the Step 1 data

Start the read-only dashboard from the project root:

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

Streamlit prints a local URL (usually `http://localhost:8501`) to open in your
browser. The dashboard shows an overview, adjusted-close history by ticker,
and individual FRED series. It reads the saved Parquet files and does not
download data or train models when it loads. FRED plots show observation
dates, not release dates. This early-stage view does not yet include
predictions or portfolio analytics.

The full project will add cleaning, features, modeling, portfolio
optimization, recommendations, and the complete dashboard in the order
specified by the PRD.

**Educational use only, not financial advice.**
