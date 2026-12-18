import unittest
import pandas as pd

from strategy import audit, plan, simulate, risk_table
from transactions import parse


class AdvisorTests(unittest.TestCase):
    def setUp(self):
        self.trades = parse(b"Date,Symbol,Action,Quantity,Price,Fees\n2025-03-28,X,Buy,2,10,0\n2025-03-30,X,Sell,1,12,1")
        self.quotes = pd.DataFrame({"X":[10.,12.,15.], "VOO":[10.,11.,12.]},
                                   index=pd.to_datetime(["2025-03-28","2025-03-31","2025-04-01"]))
        self.div = self.quotes*0
        self.div.loc["2025-03-31","X"] = 1

    def test_ledger(self):
        daily, wealth, opportunity = simulate(self.trades, self.quotes, self.div, {"X":1}, ["VOO"])
        self.assertEqual(wealth.iloc[-1]["Trade history"], 28)
        self.assertEqual(wealth.iloc[-1]["Buy and hold"], 32)
        self.assertEqual(wealth.iloc[-1]["VOO"], 24)
        self.assertEqual(opportunity.iloc[-1]["Sell to cash edge"], -4)
        self.assertAlmostEqual(risk_table(daily, wealth).at["Trade history","Return"], .4)
        _, costs, _ = simulate(self.trades, self.quotes, self.div, {"X":1}, ["VOO"], 100)
        self.assertLess(costs.iloc[-1]["Target mix"], 32)
        self.assertAlmostEqual(costs.iloc[-1]["VOO"], 24/1.01)

    def test_budget_and_audit(self):
        result = plan({"X":200}, {"X":.4, "Cash":.6}, 100)
        self.assertAlmostEqual(result["Change USD"].sum(), 100)
        with self.assertRaises(ValueError):
            plan({"X":200}, {"X":.3}, 100)
        review = audit(self.trades, self.quotes, {"Low":self.quotes+1, "High":self.quotes+2})
        self.assertEqual(review.Check.tolist(), ["Outside range","No session"])
        self.assertEqual(review.iloc[1]["Model date"], self.quotes.index[1])

    def test_missing_close(self):
        self.quotes.iloc[1, 0] = float("nan")
        with self.assertRaises(ValueError):
            simulate(self.trades, self.quotes, self.div, {"X":1}, ["VOO"])
