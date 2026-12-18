from contextlib import closing
import csv
import io
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

DATA = Path(__file__).parent / "data"


class Trade(BaseModel):
    date: date
    symbol: str = Field(pattern=r"^[A-Z0-9][A-Z0-9.-]{0,14}$")
    action: Literal["Buy", "Sell"]
    quantity: float = Field(gt=0, allow_inf_nan=False)
    price: float = Field(gt=0, allow_inf_nan=False)
    fees: float = Field(ge=0, allow_inf_nan=False)


def number(text):
    text = text.strip().replace("$", "")
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1]
    if not re.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", text):
        raise ValueError("Check number formatting")
    return float(text.replace(",", ""))


def parse(raw):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    keys = [re.sub("[^a-z]", "", h.lower()) for h in next(reader, [])]

    def column(*aliases):
        for name in aliases:
            if name in keys:
                return keys.index(name)
        raise ValueError(f"Missing {aliases[0]} column. Use the sample CSV headers.")

    d = column("date", "tradedate", "activitydate", "rundate", "transactiondate")
    s = column("symbol", "ticker", "instrument")
    a = column("action", "type", "side", "transcode", "transactiontype")
    q = column("quantity", "qty", "shares")
    p = column("price", "priceusd", "pricepershare", "unitprice", "tradeprice")
    fees = [i for i, k in enumerate(keys) if k in
            ("fees", "fee", "commission", "commissions", "feescomm", "feescommissions")]
    trades = []
    for row in reader:
        if not any(v.strip() for v in row):
            continue
        try:
            if len(row) != len(keys):
                raise ValueError("Unexpected column count")
            day = row[d].strip()
            when = datetime.strptime(day, "%m/%d/%Y" if "/" in day else "%Y-%m-%d").date()
            if when > date.today():
                raise ValueError("Future trade date")
            if "currency" in keys and row[keys.index("currency")].strip().upper() != "USD":
                raise ValueError("Use USD trades only")
            side = row[a].strip().upper()
            if side in ("BUY", "BOUGHT", "B") or side.startswith("YOU BOUGHT"):
                side = "Buy"
            elif side in ("SELL", "SOLD", "S") or side.startswith("YOU SOLD"):
                side = "Sell"
            else:
                raise ValueError("Only Buy and Sell trades are supported")
            trades.append(Trade(date=when, symbol=row[s].strip().upper(), action=side,
                                quantity=abs(number(row[q])), price=number(row[p]),
                                fees=sum(abs(number(row[i].strip() or "0")) for i in fees)))
        except (ValueError, ValidationError) as exc:
            if isinstance(exc, ValidationError):
                issue = exc.errors()[0]
                msg = f"{issue['loc'][0]} — {issue['msg']}"
            else:
                msg = str(exc)
            raise ValueError(f"CSV line {reader.line_num} — {msg}") from exc
    if not trades:
        raise ValueError("No trades found.")
    trades.sort(key=lambda t: t.date)
    balances = {}
    for t in trades:
        balances[t.symbol] = balances.get(t.symbol, 0) + (1 if t.action == "Buy" else -1)*t.quantity
        if balances[t.symbol] < -1e-8:
            raise ValueError(f"{t.symbol} on {t.date} — sale exceeds holdings. Check earlier buys, split adjustments and same-day order.")
    return trades


def snapshot(trades=None, path=DATA / "portfolio.sqlite"):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS portfolio (id INTEGER PRIMARY KEY, trades TEXT)")
        if trades is not None:
            db.execute("REPLACE INTO portfolio VALUES (1, ?)", ("\n".join(t.model_dump_json() for t in trades),))
        row = db.execute("SELECT trades FROM portfolio WHERE id=1").fetchone()
        return [Trade.model_validate_json(line) for line in row[0].splitlines()] if row else []
