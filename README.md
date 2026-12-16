# Bitcoin Live AI Paper Trader, freshness controls + accuracy KPIs

## Install
Extract this ZIP. Upload `app.py`, `market.py`, `model.py`, `account.py`, `requirements.txt`, `README.md` to your existing GitHub repository **root**, replacing matching files. Keep Streamlit's main file path `app.py`. Older `simulator.py` and `live_account.py` are unused and may be removed.

In Streamlit App settings > Secrets keep your existing Alpaca Paper API keys:

```toml
ALPACA_API_KEY = "YOUR_KEY"
ALPACA_SECRET_KEY = "YOUR_SECRET"
```

Do not put credentials in GitHub.

## Trading logic
- Live Alpaca BTC/USD bid/ask quote polled every 5 seconds; 1-minute candles fetched approximately every 40 seconds.
- The model uses only completed historical candles and labels available before the prediction candle. A new decision is considered at most once per candle.
- BUY if P(next-minute close rises) >= 65%; SELL if <= 35%; otherwise HOLD. Thresholds adjustable.
- **Stale guard**: trade only if the most recent completed candle ended within the last 45 seconds. Delayed bars cause no new trade, rather than trading an expired prediction.
- Starting virtual account $1,000; buy at ask, sell at bid, additional configurable fee and slippage, no shorting or leverage.
- Metrics: virtual account value, completed forecast count, directional accuracy, buy-signal precision, Brier score, and majority-class baseline.
- Forecast outcomes use the exact next 1-minute candle's close; missing data means unscored, not assumed correct.

## Limitations
- Local SQLite on Streamlit Community Cloud is ephemeral. Restart/redeploy may erase account and records. Download CSV regularly. A persistent database and background scheduled job are required for unattended testing.
- Page must stay open for new decisions. This is virtual simulation, NOT Alpaca paper-order execution.
- A prediction based on a just-completed candle still has processing latency; quotes can move before simulated execution. No guarantee of profitable trading.
- Accuracy KPIs are forward observations but do not imply profitable returns. Compare with baseline and monitor trade costs.
