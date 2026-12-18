# StockScope architecture

Streamlit runs locally with Python 3.12 and uv. Preview filters affect only the transaction table. The demo uses fictional data and makes no Yahoo Finance requests.

```mermaid
flowchart TB
    subgraph intake["1 · Transactions — Streamlit / app.py"]
        CSV["Broker CSV"] --> Parse["transactions.py<br/>Parse and validate with Pydantic"]
        Demo["Demo trades"] --> Parse
        Parse --> Trades["Validated trades<br/>Duplicate check and preview"]
        Parse -.->|Explicit save of uploaded trades| DB[("Local SQLite<br/>portfolio.sqlite")]
        DB -->|Load saved snapshot| Trades
    end

    subgraph market["Market data — market.py"]
        Live["yfinance<br/>Prices and distributions cached for 1 hour<br/>Sectors cached for 24 hours"]
        Sample["Demo prices<br/>Interpolate fictional closes"]
    end
    Trades -->|Live mode: tickers and start date| Live
    Trades -->|Demo mode| Sample
    Live <-->|Market data requests and responses| Yahoo["Yahoo Finance"]

    Trades -->|Full trade history| Engine
    Live -->|Daily closes| Engine
    Sample -->|Demo closes| Engine
    Engine["analytics_engine.py · Pandas<br/>Replay FIFO lots and fees<br/>Calculate positions, valuations and returns"]

    subgraph results["Streamlit and Plotly"]
        Performance["2 · Portfolio performance<br/>Allocation and ticker gains<br/>Monthly or yearly return bars"]
        Lifetime["3 · Lifetime analytics<br/>Investments, sales, proceeds and gains<br/>Value and return trends, TWR and XIRR"]
        Income["4 · Dividend income<br/>Estimated ex-date income"]
        Advisor["5 · Portfolio Advisor<br/>Audit, target weights and backtests"]
    end
    Engine -->|Positions and daily returns| Performance
    Engine -->|Valuations and cash flows| Lifetime
    Live -.->|Sectors, QQQ and S&P 500| Performance
    Trades --> Income
    Live -->|Dividends| Income
    Sample --> Income
    Engine -->|Positions| Advisor
    Trades --> Simulation["strategy.py · Scenario engine"]
    Live -->|Ranges, closes and dividends| Simulation
    Sample --> Simulation
    Simulation --> Advisor
    Lifetime --> Export["Monthly history CSV"]

    classDef input fill:#e0f4ef,stroke:#087762,color:#123c38
    classDef external fill:#e7eeff,stroke:#4566b1,color:#1b366b
    classDef core fill:#112c40,stroke:#112c40,color:#ffffff
    class CSV,Demo,Parse,Trades,Performance,Lifetime,Income,Advisor input
    class Live,Sample,Yahoo,DB,Export external
    class Engine core
```
