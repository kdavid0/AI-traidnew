# AI Stock Trading Research Dashboard

A Streamlit website with Alpaca IEX market data and Yahoo Finance fallback, a short-horizon gradient boosting model, and a historical research backtest.

## Upload to GitHub
Upload the **contents** of this folder into the root of your GitHub repository: `app.py`, `engine.py`, `alpaca_data.py`, `crypto_data.py`, `requirements.txt`, and `README.md`. Also upload `.streamlit/config.toml` if desired (optional theme). Do not upload the ZIP file itself.

If replacing an existing repo, upload all files with the same names and commit the changes. Streamlit Cloud entrypoint is `app.py`.

## Connect Alpaca
Open your Streamlit Community Cloud app settings > Secrets and add:

```toml
ALPACA_API_KEY = "YOUR_PAPER_KEY_ID"
ALPACA_SECRET_KEY = "YOUR_PAPER_SECRET"
```

Never commit credentials to GitHub. Select `Alpaca IEX (paper keys)` in the website sidebar. Press `Refresh market data` to fetch newer five-minute bars.

## Limits
- This is not tick-by-tick streaming or automatic broker paper trading. It fetches bars when the app reruns.
- The free Alpaca IEX feed is exchange-limited, not consolidated all-exchange prices. SIP requires suitable entitlements.
- Short recent history and a single chronological holdout are inadequate for proving a trading edge.
- Backtest uses optimistic same-candle-close fills, not executable next-bar fills; results may be inflated.
- Market data access requires working credentials and an internet connection on the deployed app.
- No profit is guaranteed. Test on paper before considering real-money trading.

## Bitcoin and gold additions
- `BTC/USD` uses Alpaca's crypto historical bar endpoint (US feed), with continuous 24/7 prediction labels and same-horizon backtest exits across midnight. No stock market hours filter. Crypto data may be sparse and is not a consolidated exchange-wide Bitcoin price.
- `GLD` and `IAU` are US-listed gold ETFs, **not spot gold or gold futures**. They use the existing Alpaca IEX/SIP stock feed and US stock market hours.
- The Bitcoin data endpoint does not use the paper trading keys, but equity market data still uses keys stored in Streamlit Secrets.
- All three additions are research-only; neither live broker orders nor continuous WebSocket streaming is enabled.
