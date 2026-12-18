# StockScope

StockScope is a local Streamlit app for analyzing a portfolio of USD stocks and ETFs. It reconstructs your holdings from a CSV of buys and sells, then uses Yahoo Finance data to value those positions over time. You can see which stocks contributed to gains and losses, compare returns with QQQ and the S&P 500, estimate dividend income, and test alternative allocations.

The app works from your transaction history. It has no brokerage connection and cannot place orders. Its market values cover open securities only. To calculate a complete account balance, you would also need a cash ledger.

## Run the app

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.12. The project pins Python 3.12 in `.python-version` and locks dependencies in `uv.lock`. From the folder containing this README, run the following commands in PowerShell.

```powershell
uv sync --locked
uv run --locked streamlit run app.py
```

Open [StockScope at 127.0.0.1:8501](http://127.0.0.1:8501). Leave the terminal running while you use the app. Press **Ctrl+C** in that terminal to stop it.

**For a first look**, select **Explore demo holdings** on the first tab. This loads fictional trades, interpolated prices and sample dividends without contacting Yahoo Finance. Switch to **Project1 CSV** or **Upload CSV** to use market data and benchmark comparisons.

## What each tab does

| Tab | What you can do |
| --- | --- |
| **Portfolio performance** | See the holdings count and total value inside a donut chart with allocation by ticker or sector, inspect each stock’s gains and losses, and compare monthly, yearly and cumulative price returns with QQQ and the S&P 500. Download daily cumulative returns. |
| **Transactions** | Choose a data source, check duplicate warnings, filter the preview by ticker or action, refresh market data and optionally save an upload. Preview filters leave the analysis unchanged. |
| **Lifetime analytics** | Review purchases, gross sales, net proceeds, realized gains and total gains. Switch the trend chart between portfolio value, cumulative return and gains. Download monthly history. |
| **Dividend income** | See estimated lifetime and year-to-date gross dividends, monthly or yearly income by ticker, and the shares eligible for each distribution. Download the dividend history. |
| **Portfolio Advisor** | Audit trade prices, review concentration, model a new contribution, edit target weights and backtest trading decisions. Download the allocation plan and transaction-level comparisons. |

## Analyze your portfolio

1. In **Transactions**, choose **Upload CSV** and select your brokerage export. You can [download the sample CSV](data/sample.csv) to see the expected layout. Its tickers are fictional, so choose **Demo** to explore those trades with matching prices.
2. Check the trade count and any duplicate warnings. Identical rows are retained because two separate orders can have the same details. Correct accidental duplicates in the source file and upload it again.
3. Leave **Compare with QQQ and the S&P 500 index** enabled to see benchmark charts and include QQQ and VOO in the Advisor simulation.
4. Open **Portfolio Advisor → Execution price audit**. Review dates without a trading session and prices outside the daily range before relying on the charts. A flag calls for checking the broker record. The app leaves the original file untouched.
5. Open **Portfolio performance** for the benchmark comparison, **Lifetime analytics** for the value of open positions over time, or **Dividend income** for estimated distributions.

**Using the workspace example:** The **Project1 CSV** option appears when `Project1/Sample Data.csv` (optional, excluded from distribution) exists beside the project folder. It reads that file directly. Several example trades have dates or prices that differ from Yahoo’s regular-session data. Use the Advisor’s close-price switch to see how much those differences affect the simulation.

### CSV requirements

Use a UTF-8 comma-separated file with headers and one trade per row. The first five columns below are required. Column order does not matter.

```csv
Date,Symbol,Action,Quantity,Price,Fees
2025-01-03,AAPL,Buy,10,240.00,1.00
2025-02-03,AAPL,Sell,3,230.00,1.00
```

| Column | Expected value |
| --- | --- |
| `Date` | Trade date in `YYYY-MM-DD` or `MM/DD/YYYY` format. Future dates are rejected. |
| `Symbol` | Yahoo Finance ticker. The importer also recognizes `ticker` and `instrument`. |
| `Action` | `Buy` or `Sell`. The importer also recognizes the header `transaction_type`. |
| `Quantity` | Number of shares, including fractional shares. The action determines the direction. |
| `Price` | Positive execution price per share in USD. |
| `Fees` | Optional total fee for that trade in USD. Blank or omitted fees count as zero. |

Include the opening purchases for every sale. The importer sorts trades by date and preserves file order within each day. A sale that exceeds the shares held stops the import. Long positions only are supported.

Remove rows for deposits, withdrawals, transfers, interest, dividends and options before importing. If the file has a `Currency` column, every row must be USD. For stock splits, adjust historical share quantities and execution prices to match Yahoo’s split-adjusted closing prices. StockScope does not adjust brokerage records automatically.

## How to interpret the results

### Holdings and returns

StockScope uses first-in, first-out (FIFO) accounting. A sale uses the oldest remaining shares first. Purchase fees increase cost basis, and selling fees reduce proceeds.

| Measure | Calculation |
| --- | --- |
| Portfolio value | Shares still held × latest available closing price for each ticker, summed across holdings |
| Lifetime investments | All purchases plus buy fees, including purchases funded by earlier sales |
| Net proceeds | Gross sales minus selling fees |
| Total gain or loss | Portfolio value + net proceeds − lifetime investments |
| Total return | Total gain or loss ÷ lifetime investments |
| Time-weighted return | Daily returns compounded with purchases entering at the start of the day and net sales leaving at the end |
| XIRR | Annualized return using dated purchases, net sales and the ending value of holdings |

Total return counts reinvested purchases again in the denominator. Use the time-weighted comparison to assess performance against an index. XIRR is blank when the cash flows lack a single change from negative to positive, the ending valuation is missing, or the solver cannot find a supported rate.

### Why the tabs can show different returns

- **Portfolio performance** compares price returns from the first common close against QQQ and the S&P 500 index (`^GSPC`). The comparison moves non-session trades to the next available session and retains execution prices. The first and last periods can be partial.
- **Lifetime analytics** keeps the original trade dates. Both this tab and Portfolio performance exclude dividends and uninvested cash. Missing closing prices can leave gaps in values and returns.
- **Dividend income** multiplies shares held immediately before each ex-dividend date by the distribution per share, rounded to cents per event. It includes previously sold holdings. These are gross estimates before withholding. Verify payment dates, deposits and reinvestments against your broker statement.
- **Portfolio Advisor** models cash and dividends separately. It uses VOO as an investable S&P 500 proxy so the simulation can include fund distributions. Its results can differ from the price-only index comparison.

## Try a rebalancing scenario

1. In **Portfolio Advisor**, set the single-position review threshold. The weights show direct holdings and omit indirect exposure through ETFs.
2. Edit the target percentages until they total **100%**, including cash. For the Project1 example with benchmarks enabled, the starting mix is 45% VOO, 25% QQQ, 8% MSFT, 7% AAPL, 5% TSLA and 10% cash. These are editable examples.
3. Enter an optional new contribution. **Change USD** shows how much to add to or reduce each position. The plan starts with open holdings and assumes zero existing cash. It excludes taxes and execution costs. The contribution affects today’s plan only.
4. In **Strategy backtest**, compare trade history, buy and hold, the target mix and the enabled benchmark funds. Switch between cumulative return, account value and drawdown. Review volatility, Sharpe ratio, maximum drawdown and beta against VOO.
5. Turn on **Replace recorded execution prices with session closes** to test sensitivity to trade prices. This also changes the simulated purchase budgets. Expand **Opportunity cost by transaction** to review individual decisions. The scenarios overlap, so do not sum the rows.

The backtest treats each purchase plus fees as new funding for every strategy. Trade history keeps net sale proceeds in cash. Buy and hold repeats every purchase and skips sales. The target mix rebalances at the first available close each quarter. Fractional shares are allowed. Optional trading costs apply to simulated fund and target trades.

Dividends enter cash on ex-dates. Cash earns zero, and taxes are excluded. Volatility and Sharpe use 252 trading sessions per year and a zero risk-free rate. The simulation applies today’s asset choices to historical data, so it cannot establish future outperformance.

## Data, privacy and troubleshooting

- **Market data:** Live analysis sends ticker symbols and the requested start date to Yahoo Finance through yfinance. Prices and dividends are cached for one hour and sector lookups for one day. Use **Transactions → Refresh prices and dividends** to refresh the market history.
- **Local storage:** The server listens on `127.0.0.1`. To keep an upload, expand **Save on this computer**, confirm replacement and select **Save transactions**. Reopen it with **Saved locally**. The single unencrypted SQLite snapshot in `data/portfolio.sqlite` is readable by anyone with access to that file.
- **Missing results:** Check ticker spelling, the trading dates and the internet connection. A missing quote for an open position can prevent a complete valuation. The Advisor backtest requires price history for the selected assets. The app uses provider dates and trade dates without a separate exchange calendar.
- **Sale exceeds holdings:** Check for missing opening buys, incorrect same-day order or inconsistent split adjustments.

## Development and testing

[Architecture diagram](../architecture/portfolio-architecture.md) · [Editable Mermaid source](../architecture/portfolio-architecture.mmd)

Streamlit runs [app.py](app.py). Pydantic validates trades, pandas reconstructs holdings and returns, Plotly draws the charts, and SQLite stores the optional local snapshot.

Run the offline tests from the project directory.

```powershell
uv run --locked python -m unittest discover -s tests -v
```

To include the Yahoo Finance integration test, enable it for the current PowerShell session and clear the flag afterward.

```powershell
$env:LIVE_TEST = "1"
uv run --locked python -m unittest discover -s tests -v
Remove-Item Env:LIVE_TEST
```
