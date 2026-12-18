"""Exploratory portfolio scenarios. All trade data remains read-only."""
from collections import defaultdict
from math import sqrt

import pandas as pd


def audit(trades, quotes, ranges):
    rows = []
    for t in trades:
        date = pd.Timestamp(t.date)
        idx = quotes.index.searchsorted(date)
        session = quotes.index[idx] if idx < len(quotes) else pd.NaT
        low, high = [ranges[k].at[date, t.symbol] if k in ranges and date in quotes.index
                     and t.symbol in ranges[k] else float("nan") for k in ("Low", "High")]
        if date != session:
            flag = "No session"
        elif pd.isna(low) or pd.isna(high):
            flag = "Range missing"
        elif t.price < low - .01 or t.price > high + .01:
            flag = "Outside range"
        else:
            flag = "In range"
        rows.append([date, t.symbol, t.action, t.quantity, t.price, low, high, session, flag])
    return pd.DataFrame(rows, columns=["Date", "Symbol", "Action", "Shares", "Price", "Low", "High",
                                       "Model date", "Check"])


def plan(values, targets, contribution):
    if abs(sum(targets.values()) - 1) > .000001 or min(targets.values()) < 0:
        raise ValueError("Target weights must total 100%.")
    result = pd.DataFrame({"Current USD": values, "Target weight": targets}).fillna(0.)
    total = result["Current USD"].sum()
    result["Current weight"] = result["Current USD"] / total if total else 0.
    result["Target USD"] = (total + contribution) * result["Target weight"]
    result["Change USD"] = result["Target USD"] - result["Current USD"]
    return result[["Current weight", "Target weight", "Current USD", "Target USD", "Change USD"]]


def simulate(trades, quotes, dividends, weights, benchmarks, fee_bps=0, use_close=False):
    assets = sorted({t.symbol for t in trades} | set(benchmarks) |
                    {s for s, w in weights.items() if w and s != "Cash"})
    prices = quotes.reindex(columns=assets).dropna(how="all").sort_index()
    prices = prices.loc[pd.Timestamp(trades[0].date):]
    if prices.empty or prices.isna().any().any():
        raise ValueError("Some assets lack price history. Check symbols or remove unavailable target funds.")
    if any(s not in dividends or dividends[s].dropna().empty for s in assets):
        raise ValueError("Dividend history is unavailable for one or more assets.")
    div = dividends.reindex(index=prices.index, columns=assets).fillna(0)
    events = defaultdict(list)
    for t in trades:
        idx = prices.index.searchsorted(pd.Timestamp(t.date))
        if idx == len(prices):
            raise ValueError("Waiting for a market close after the most recent trade.")
        events[prices.index[idx]].append(t)
    names = ["Trade history", "Buy and hold", "Target mix", *benchmarks]
    allocations = {"Target mix": weights, **{s: {s: 1.} for s in benchmarks}}
    shares = {name: defaultdict(float) for name in names}
    cash = dict.fromkeys(names, 0.)
    fee = fee_bps / 10000
    records, deposits, opportunities = [], [], []
    last = prices.iloc[-1]
    future_div = div.iloc[::-1].cumsum().iloc[::-1] - div
    quarter = None
    for day, close, payouts in zip(prices.index, prices.to_dict("records"), div.to_dict("records")):
        for name in names:
            cash[name] += sum(q * payouts[s] for s, q in shares[name].items())
        funding = 0.
        for t in events[day]:
            s = t.symbol
            price = close[s] if use_close else t.price
            buy = t.action == "Buy"
            amount = t.quantity * price + (t.fees if buy else -t.fees)
            if buy:
                funding += amount
                shares["Buy and hold"][s] += t.quantity
                shares["Trade history"][s] += t.quantity
            else:
                shares["Trade history"][s] -= t.quantity
                cash["Trade history"] += amount
            hold_value = t.quantity * (last[s] + future_div.at[day, s])
            row = {"Trade date": t.date, "Ticker": s, "Side": t.action, "Trade USD": amount,
                   "Stock held USD": hold_value, "Sell to cash edge": None if buy else amount - hold_value}
            for b in benchmarks:
                alternative = amount / (1+fee) / close[b] * (last[b] + future_div.at[day, b])
                row[b + " vs stock"] = alternative - hold_value
            opportunities.append(row)

        for name, target in allocations.items():
            if name == "Target mix" and quarter != day.to_period("Q") and quarter is not None:
                # Solve for post-cost wealth so buys, sells and cash balance.
                old = {s: q * close[s] for s, q in shares[name].items()}
                wealth = cash[name] + sum(old.values())
                net = wealth
                for _ in range(10):
                    turnover = sum(abs(net*target.get(s, 0)-old.get(s, 0)) for s in assets)
                    net = wealth - turnover * fee
                cash[name] = net * target.get("Cash", 0)
                shares[name].clear()
                for s, w in target.items():
                    if s != "Cash" and w:
                        shares[name][s] = net*w/close[s]
            if funding:
                cash[name] += funding*target.get("Cash", 0)
                for s, w in target.items():
                    if s != "Cash" and w:
                        shares[name][s] += funding*w/(1+fee)/close[s]
        quarter = day.to_period("Q")
        records.append({name: cash[name] + sum(q*close[s] for s, q in shares[name].items())
                        for name in names})
        deposits.append(funding)
    wealth = pd.DataFrame(records, index=prices.index)
    base = wealth.shift(1, fill_value=0).add(pd.Series(deposits, index=prices.index), axis=0)
    daily = wealth.div(base.where(base > 0)) - 1
    if daily.isna().any().any():
        raise ValueError("Insufficient positive starting capital to calculate returns.")
    return daily, wealth, pd.DataFrame(opportunities)


def risk_table(daily, wealth):
    growth = (1+daily).cumprod()
    volatility = daily.std()
    result = pd.DataFrame({"End USD": wealth.iloc[-1], "Return": growth.iloc[-1]-1,
                           "Volatility": volatility*sqrt(252),
                           "Sharpe": daily.mean()/volatility.where(volatility > 1e-12)*sqrt(252),
                           "Max drawdown": (growth/growth.cummax().clip(lower=1)-1).min()})
    if "VOO" in daily and daily.VOO.var() > 1e-14:
        result["Beta vs VOO"] = daily.cov()["VOO"]/daily.VOO.var()
    for name in ("QQQ", "VOO"):
        if name in daily:
            result["vs " + name + " (pp)"] = 100*(result.Return-result.at[name, "Return"])
    return result
