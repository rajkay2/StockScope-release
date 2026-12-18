import unittest
import os
from tempfile import TemporaryDirectory
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from transactions import parse, snapshot, DATA
from analytics_engine import calculate, returns, xirr
from market import sample_prices

HEADER = "Date,Symbol,Action,Quantity,Price,Fees\n"


class PortfolioTests(unittest.TestCase):
    def test_comparison(self):
        from benchmarks import compare, compound
        trades = parse((HEADER+"2024-01-05,X,Buy,1,90,0\n2024-01-07,X,Buy,1,100,0").encode())
        quotes = pd.DataFrame({"X":[100,110], "QQQ":[100,105], "^GSPC":[200,198]},
                              index=pd.to_datetime(["2024-01-05","2024-01-08"]))
        daily, shifted = compare(trades, quotes)
        self.assertEqual(len(shifted), 1)
        final = compound(daily).iloc[-1]
        self.assertAlmostEqual(final.Portfolio, .10)
        self.assertAlmostEqual(final.QQQ, .05)
        self.assertAlmostEqual(final["S&P 500"], -.01)
        with self.assertRaises(ValueError):
            compare(trades, quotes.drop(columns=["QQQ"]))

    def test_dividends(self):
        from dividends import income_events
        trades = parse((HEADER+"2025-01-01,X,Buy,2.5,10,0\n2025-01-02,X,Sell,1,12,0\n"
                        "2025-01-04,X,Sell,1.5,12,0\n2025-01-01,Y,Buy,1,10,0").encode())
        rates = pd.DataFrame({"X":[1,.25,.1,.2,1,1]}, index=pd.date_range("2025-01-01", periods=6))
        events, missing = income_events(trades, rates, pd.Timestamp("2025-01-05"))
        self.assertEqual(events["Estimated USD"].tolist(), [.63, .15, .30])
        self.assertEqual(missing, ["Y"])
        events, _ = income_events(trades, rates*0, pd.Timestamp("2025-01-05"))
        self.assertTrue(events.empty)

    def test_fifo(self):
        trades = parse((HEADER+"2024-01-01,X,Buy,10,10,2\n2024-01-02,X,Buy,5,20,0\n2024-01-03,X,Sell,12,25,3").encode())
        prices = pd.DataFrame({"X":[10,20,30]}, index=pd.date_range("2024-01-01", periods=3))
        h, p = calculate(trades, prices)
        last = h.iloc[-1]
        self.assertAlmostEqual(last.Basis, 60)
        self.assertAlmostEqual(last.Realized, 155)
        self.assertEqual(last.Gain, 185)
        self.assertEqual(last.Proceeds, 297)
        self.assertEqual(last.Value, 90)
        self.assertAlmostEqual(returns(h, "M").iloc[0], (100/102)*(300/200)*(387/300)-1)
        h, _ = calculate(trades, prices.iloc[:2])
        self.assertTrue(pd.isna(h.iloc[-1].Value))
        self.assertTrue(pd.isna(returns(h, "M").iloc[0]))

    def test_errors(self):
        for row in ["2025-01-02,X,Sell,1,10,0", "2025-02-31,X,Buy,1,10,0",
                    "2025-01-01,X,Buy,0,10,0", "2025-01-01,X,Dividend,1,10,0"]:
            with self.assertRaises(ValueError):
                parse((HEADER+row).encode())

    def test_sample(self):
        trades = parse((DATA/"sample.csv").read_bytes())
        with TemporaryDirectory() as folder:
            db = Path(folder)/"test.sqlite"
            snapshot(trades, db)
            self.assertEqual(snapshot(path=db), trades)
        h, _ = calculate(trades, sample_prices())
        self.assertEqual(h.iloc[-1].Gain, 1910)
        self.assertEqual(h.iloc[-1].Value, 10915)

    def test_closed(self):
        trades = parse((HEADER+"2023-01-01,X,Buy,1,100,0\n2024-01-01,X,Sell,1,110,0").encode())
        h, _ = calculate(trades, pd.DataFrame(index=pd.DatetimeIndex([])))
        self.assertEqual(h.iloc[-1].Value, 0)
        self.assertAlmostEqual(xirr(h), .1)

    @unittest.skipUnless(os.getenv("LIVE_TEST"), "Opt-in Yahoo Finance test")
    def test_live_upload(self):
        app = AppTest.from_file(str(DATA.parent / "app.py"), default_timeout=60).run()
        raw = (HEADER+"2025-01-03,AAPL,Buy,2,100,1").encode()
        app.file_uploader[0].set_value(("trades.csv", raw, "text/csv")).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertTrue(app.metric)
        self.assertNotEqual(app.metric[0].value, "—")
        self.assertTrue({"QQQ", "S&P 500"}.issubset({m.label for m in app.metric}))
        app.checkbox[-1].uncheck().run()
        self.assertFalse(app.exception)

    def test_ui(self):
        app = AppTest.from_file(str(DATA.parent / "app.py"), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.tabs), 5)
        self.assertEqual(app.tabs[0].label, "Portfolio performance")
        self.assertEqual(app.tabs[1].label, "Transactions")
        self.assertEqual(app.tabs[-1].label, "Portfolio Advisor")
        app.tabs[0].button[0].click().run()
        self.assertEqual(app.segmented_control[0].value, "Demo")
        self.assertIn("4 holdings", app.tabs[0].get("plotly_chart")[0].proto.spec)
        self.assertFalse(app.exception)
        self.assertIn("$1,910.00", [m.value for m in app.metric])
        self.assertIn("Lifetime estimate", [m.label for m in app.metric])
        def summary():
            return next(m.value for m in app.tabs[4].markdown if m.value.startswith("- **"))
        self.assertIn("20% threshold", summary())
        app.slider[0].set_value(100).run()
        self.assertIn("No direct position", summary())
        app.radio[2].set_value("Yearly")
        app.radio[0].set_value("Yearly")
        app.radio[1].set_value("Total return").run()
        self.assertFalse(app.exception)
