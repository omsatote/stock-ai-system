# AI-Based Stock Market Prediction and Portfolio Optimization

An educational, step-by-step Python project for exploring how market data,
time-series models, news sentiment, and portfolio risk analysis can fit into
one research workflow.

> **Educational use only, not financial advice.** This project is not a
> trading bot and does not promise returns.

## Project at a glance

The long-term goal follows the supplied capstone PRD: forecast next-day
adjusted-price log returns, evaluate models on chronological data, test news
sentiment, and use risk-aware portfolio methods to explain possible
allocations. The project is being implemented one stage at a time.

### What is implemented now

- Download daily market observations for 10 configured US equities, the
  S&P 500 benchmark, and the VIX index.
- Download four macroeconomic series from FRED.
- Save the raw data as Parquet files under `data/raw/`.
- Browse the downloaded data in a read-only Streamlit dashboard.
- Run offline tests for configuration validation, data reshaping, and
  dashboard pages.

### What is not implemented yet

Data cleaning and its quality report, technical features, EDA, financial
math, forecasting models, sentiment analysis, portfolio optimization, and
BUY/HOLD/SELL recommendations remain future steps. The dashboard currently
shows data only; it does not display predictions or investment results.

## Visual guide

### End-to-end project workflow

Blue boxes are implemented. Dashed boxes are planned and are not yet
available in this repository.

<p align="center">
  <img src="docs/images/project-workflow.svg"
       alt="Flowchart from public market and macro sources through ingestion, planned processing and models, portfolio recommendations, and a dashboard that reads saved outputs"
       width="100%">
</p>

### Dashboard pages available now

This is a map of the current dashboard, not a screenshot or a forecast. The
page displays actual saved data when you run it locally.

<p align="center">
  <img src="docs/images/dashboard-guide.svg"
       alt="Guide to the current dashboard: overview, market price explorer, and FRED macro series explorer"
       width="100%">
</p>

## Data sources and outputs

The settings live in [`config.yaml`](config.yaml):

| Data | Current configuration | Saved file |
|---|---|---|
| Equities | AAPL, MSFT, JPM, XOM, JNJ, PG, NVDA, KO, CAT, HD | `data/raw/prices.parquet` |
| Benchmark | S&P 500 (`^GSPC`) | `data/raw/prices.parquet` |
| Volatility index | VIX (`^VIX`) | `data/raw/prices.parquet` |
| FRED macro series | DGS10, DGS3MO, CPIAUCSL, UNRATE | `data/raw/macro.parquet` |

The configured start date is 2015-01-01. The end date defaults to the current
date, which Yahoo Finance treats as an exclusive bound. This provides more
than the PRD's minimum eight years of history when the data sources return
the requested observations.

`prices.parquet` is a tidy table with one row per date and symbol. Its columns
are `date`, `ticker`, `Open`, `High`, `Low`, `Close`, `Adj Close`, and
`Volume`. Adjusted close is retained for stock-return calculations. If Yahoo
does not provide an adjusted-close field for an index, its close is used
instead; indices do not have stock splits or dividends.

`macro.parquet` is a tidy table with `date`, `series`, and `value` columns.
Its dates are FRED observation dates, **not necessarily the dates the data
became public**. Do not use a macro value in a historical prediction before
its release date. The point-in-time release-date alignment is not implemented
yet.

The Parquet downloads are excluded from Git: run ingestion locally to create
them. The dashboard deliberately leaves missing raw values visible rather
than filling or inventing observations.

## Run it locally

Use Python 3.11 from the project root. On Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 1. Download the data

Network access to Yahoo Finance and FRED is required:

```powershell
python -m src.ingest
```

Expected output: the command reports the number of saved price and macro
rows and the paths under `data/raw/`. Counts vary with the run date and the
source data. The raw download is not the cleaned, gap-free panel required
for modelling.

### 2. Open the dashboard

```powershell
python -m streamlit run dashboard/app.py
```

Open the local URL printed by Streamlit, usually
[http://localhost:8501](http://localhost:8501). The app reads the saved
Parquet files and caches them during the session; it does not download data
or train models when it loads.

Current pages:

1. **Overview** — available symbols and series, row counts, and date coverage.
2. **Market data** — choose a symbol and date range to inspect adjusted-close
   history and its raw rows.
3. **Macro data** — choose a FRED series to inspect its observations and
   values.

If the Parquet files are missing, run the ingestion command first.

### 3. Run tests

```powershell
python -m unittest discover -s tests -v
```

The tests are offline and do not download data.

## Repository layout

```text
.
├── config.yaml                 # Universe and source settings
├── data/
│   ├── raw/                    # Downloaded Parquet files (git-ignored)
│   └── processed/              # Reserved for cleaned/features data
├── dashboard/
│   └── app.py                  # Read-only Streamlit data explorer
├── docs/
│   └── images/                 # README workflow and dashboard diagrams
├── models/                     # Reserved for saved model artifacts
├── notebooks/                  # Reserved for EDA
├── reports/                    # Reserved for reports and figures
├── src/
│   └── ingest.py               # Yahoo Finance and FRED downloader
├── tests/
│   ├── test_dashboard.py
│   └── test_ingest.py
└── requirements.txt            # Pinned packages for current project stage
```

## Build roadmap

The remaining project stages will be implemented in this order:

1. **Ingestion** — download prices, benchmark, volatility index, and macro
   observations.
2. **Cleaning** — remove duplicate dates before calendar alignment, handle
   short gaps without back-filling, flag suspicious returns, validate OHLC,
   and generate a data-quality report.
3. **Features and EDA** — calculate lagged indicators, generate sequence
   windows, and document exploratory findings.
4. **Financial math** — implement returns, covariance, Beta, Sharpe,
   drawdown, and gradient-descent regression from scratch; compare with
   established libraries.
5. **Classical ML** — compare a naive baseline with linear/Ridge, Random
   Forest, XGBoost, and SVR on chronological splits.
6. **Deep learning** — evaluate LSTM, GRU, BiLSTM, and Transformer models
   against the same held-out dates.
7. **Sentiment** — score news with FinBERT and VADER, align after-market
   articles to the next session, and measure results with and without
   sentiment.
8. **Portfolio** — optimize weights without using the test period, check the
   efficient frontier with Monte Carlo portfolios, and backtest against
   equal-weight and benchmark portfolios.
9. **Recommendations** — explain transparent BUY/HOLD/SELL and rebalancing
   rules.
10. **Full dashboard and report** — present saved results without retraining
    in the dashboard.

No model performance, backtest result, or expected return is reported until
it has actually been measured using the prescribed leakage-safe evaluation.

## Technology

Python 3.11, pandas, NumPy, yfinance, pandas-datareader/FRED, PyYAML,
PyArrow/Parquet, Plotly, Streamlit, and `unittest`. Additional ML and finance
packages will be added when their project stages are implemented.

## Important limitations

- Raw data can contain missing rows and non-trading dates; the cleaning
  pipeline has not been built yet.
- FRED observation dates are not release dates. Historical macro features
  must be aligned to when each value was actually available.
- The current dashboard is a data viewer, not a predictor or portfolio
  recommendation tool.
- Financial markets are uncertain. Educational outputs are not personal
  investment advice.
