from collections import defaultdict, deque
from math import isfinite

import pandas as pd


def calculate(trades, prices):
    """Replay split-normalized trades in FIFO order on quote and transaction dates."""
    events = defaultdict(list)
    for t in trades:
        events[pd.Timestamp(t.date)].append(t)
    dates = sorted(set(events) | set(prices.index[prices.index >= min(events)]))
    lots = defaultdict(deque)
    shares, costs, profits = defaultdict(float), defaultdict(float), defaultdict(float)
    invested = gross = proceeds = realized = basis = previous = 0.0
    history = []
    for day in dates:
        buys = sales = 0.0
        for t in events[day]:
            s, q = t.symbol, t.quantity
            amount = q * t.price
            if t.action == "Buy":
                cost = amount + t.fees
                lots[s].append((q, cost/q))
                shares[s] += q
                costs[s] += cost
                basis += cost
                buys += cost
                continue
            gross += amount
            sales += amount - t.fees
            removed = 0.0
            while q > 0 and lots[s]:
                size, unit = lots[s].popleft()
                used = min(q, size)
                removed += used*unit
                q -= used
                if size > used:
                    lots[s].appendleft((size-used, unit))
            if q > 1e-8:
                raise ValueError(f"Insufficient shares of {s}")
            shares[s] -= t.quantity
            costs[s] -= removed
            basis -= removed
            profit = amount - t.fees - removed
            profits[s] += profit
            realized += profit

        invested += buys
        proceeds += sales
        active = {s: n for s, n in shares.items() if n > 1e-9}
        quotes = prices.loc[day] if day in prices.index else {}
        value = sum(n * quotes.get(s, float("nan")) for s, n in active.items())
        gain = value + proceeds - invested
        capital = previous + buys
        daily = (value + sales) / capital - 1 if capital > 0 else (0 if capital == 0 else float("nan"))
        history.append(dict(Date=day, Investments=invested, Sales=gross, Proceeds=proceeds,
                            Realized=realized, Basis=max(0, basis), Value=value, Gain=gain,
                            Return=gain/invested, Daily=daily, CashFlow=sales-buys))
        previous = value

    frame = pd.DataFrame(history).set_index("Date")
    rows = []
    for s in shares:
        quote = quotes.get(s, float("nan"))
        market = quote*active[s] if s in active else 0
        rows.append(dict(Symbol=s, Shares=max(0, shares[s]), Basis=max(0, costs[s]),
                         Value=market, Realized=profits[s], Unrealized=market-costs[s]))
    return frame, pd.DataFrame(rows)


def returns(history, frequency):
    # Missing valuations invalidate the whole affected interval.
    daily = history.Daily
    groups = daily.groupby(daily.index.to_period(frequency))
    return groups.apply(lambda r: (1+r).prod(skipna=False)-1)


def xirr(history):
    """Solve dated cash flows for conventional investments with one sign change."""
    flows = history.CashFlow.copy()
    flows.iloc[-1] += history.Value.iloc[-1]
    flows = flows[flows.abs() > 1e-8]
    if len(flows) < 2 or flows.iloc[0] >= 0 or flows.iloc[-1] <= 0:
        return None
    if (flows.lt(0).astype(int).diff() > 0).any():
        return None
    years = (flows.index - flows.index[0]).days.to_numpy()/365
    def npv(rate):
        return (flows.to_numpy()/(1+rate)**years).sum()
    low, high = -0.9999, 10000.0
    if not isfinite(history.Value.iloc[-1]) or npv(low) < 0 or npv(high) > 0:
        return None
    for _ in range(80):
        mid = (low+high)/2
        if npv(mid) > 0:
            low = mid
        else:
            high = mid
    return mid
