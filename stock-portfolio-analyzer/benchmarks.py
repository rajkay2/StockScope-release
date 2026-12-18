import pandas as pd

from analytics_engine import calculate

BENCHMARKS = {"QQQ": "QQQ", "^GSPC": "S&P 500"}


def compare(trades, quotes):
    """Compare close-to-close price returns on the same trading calendar."""
    prices = quotes.reindex(columns=list(BENCHMARKS)).rename(columns=BENCHMARKS)
    if prices.empty or prices.isna().all().any():
        raise ValueError("QQQ and S&P 500 prices are both required.")
    sessions = quotes.dropna(how="all").index
    adjusted, moved = [], []
    for t in trades:
        i = sessions.searchsorted(pd.Timestamp(t.date))
        if i == len(sessions):
            raise ValueError("Waiting for a market close after the last trade.")
        day = sessions[i].date()
        if day != t.date:
            moved.append(f"{t.date} → {day}")
        adjusted.append(t.model_copy(update={"date": day}))
    history, _ = calculate(adjusted, quotes.loc[sessions])
    prices = prices.loc[history.index]
    if prices.isna().any().any() or history.Value.isna().any():
        raise ValueError("Missing closes prevent a full comparison. Refresh prices or check the tickers.")
    daily = prices.pct_change(fill_method=None)
    daily.insert(0, "Portfolio", history.Daily)
    daily.iloc[0] = 0.0
    return daily, moved


def compound(daily, frequency=None):
    if frequency:
        return (1 + daily).groupby(daily.index.to_period(frequency)).prod() - 1
    return (1 + daily).cumprod() - 1
