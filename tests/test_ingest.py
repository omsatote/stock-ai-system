from datetime import date
import unittest

import pandas as pd

from src.ingest import normalize_macro, normalize_prices, validate_config


class IngestionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = {
            "data": {
                "start_date": "2015-01-01",
                "end_date": "2023-01-01",
                "universe": [
                    "AAPL",
                    "MSFT",
                    "JPM",
                    "XOM",
                    "JNJ",
                    "PG",
                    "NVDA",
                    "KO",
                    "CAT",
                    "HD",
                ],
                "benchmark": "^GSPC",
                "volatility_index": "^VIX",
                "macro_series": ["DGS10", "CPIAUCSL"],
            }
        }

    def test_config_accepts_eight_year_range_and_returns_all_market_symbols(self) -> None:
        start, end, symbols, macro_series = validate_config(
            self.config, today=date(2023, 1, 1)
        )

        self.assertEqual(start, date(2015, 1, 1))
        self.assertEqual(end, date(2023, 1, 1))
        self.assertEqual(len(symbols), 12)
        self.assertEqual(symbols[-2:], ["^GSPC", "^VIX"])
        self.assertEqual(macro_series, ["DGS10", "CPIAUCSL"])

    def test_config_rejects_short_history(self) -> None:
        self.config["data"]["end_date"] = "2022-12-31"

        with self.assertRaisesRegex(ValueError, "at least 8 years"):
            validate_config(self.config, today=date(2023, 1, 1))

    def test_normalize_prices_handles_field_then_ticker_multiindex(self) -> None:
        fields = ["Open", "High", "Low", "Close", "Adj Close", "Volume"]
        columns = pd.MultiIndex.from_product(
            [fields, ["AAPL", "^GSPC"]], names=["Price", "Ticker"]
        )
        values = [[float(i + 1) for i in range(len(columns))]]
        downloaded = pd.DataFrame(
            values, index=pd.to_datetime(["2024-01-02"]), columns=columns
        )

        result = normalize_prices(downloaded, ["AAPL", "^GSPC"])

        self.assertEqual(list(result.columns), ["date", "ticker", *fields])
        self.assertEqual(result["ticker"].tolist(), ["AAPL", "^GSPC"])
        self.assertTrue((result["date"] == pd.Timestamp("2024-01-02")).all())
        self.assertEqual(result.loc[0, "Adj Close"], 9.0)

    def test_normalize_prices_uses_close_for_unadjusted_index_only(self) -> None:
        fields = ["Open", "High", "Low", "Close", "Volume"]
        columns = pd.MultiIndex.from_product(
            [fields, ["^VIX"]], names=["Price", "Ticker"]
        )
        downloaded = pd.DataFrame(
            [[10.0, 12.0, 9.0, 11.0, 1000.0]],
            index=pd.to_datetime(["2024-01-02"]),
            columns=columns,
        )

        result = normalize_prices(downloaded, ["^VIX"], close_only_symbols=["^VIX"])

        self.assertEqual(result.loc[0, "Adj Close"], result.loc[0, "Close"])
        with self.assertRaisesRegex(ValueError, "Adj Close"):
            normalize_prices(downloaded, ["AAPL"])

    def test_normalize_macro_returns_tidy_observation_rows(self) -> None:
        observations = pd.DataFrame(
            {"DGS10": [3.8, 3.9], "UNRATE": [3.7, 3.7]},
            index=pd.to_datetime(["2024-01-02", "2024-01-03"]),
        )

        result = normalize_macro(observations)

        self.assertEqual(list(result.columns), ["date", "series", "value"])
        self.assertEqual(len(result), 4)
        self.assertEqual(set(result["series"]), {"DGS10", "UNRATE"})


if __name__ == "__main__":
    unittest.main()
