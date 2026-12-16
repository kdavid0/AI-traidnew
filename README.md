# Bitcoin Live 5-Second Monitor + Virtual $1,000 Trader

## Deployment
Upload `app.py`, `market.py`, `simulator.py`, `live_account.py`, `requirements.txt`, `README.md` to your existing GitHub repository root, replacing matching names. Streamlit entrypoint remains `app.py`. Old `data.py`, `engine.py`, `tracker.py` can remain but are unused.

Your Alpaca paper market data keys should already be in Streamlit Secrets:

```toml
ALPACA_API_KEY = "YOUR_KEY"
ALPACA_SECRET_KEY = "YOUR_SECRET"
```

Do NOT put keys in GitHub or share them in chat.

## How it works
- Every **5 seconds**, while the website is open, polls Alpaca BTC/USD latest bid and ask.
- Downloads recent completed 1-minute historical BTC bars about once per minute; trains a gradient-boosting next-minute direction classifier on the first 70% of bars and calculates decisions on the remaining 30%.
- On the newest completed minute bar only, records one BUY/SELL decision. BUY converts all virtual USD into BTC at ask; SELL converts BTC into USD at bid. Repeated same-side decisions become HOLD executions.
- Virtual balance starts at $1,000; fee and additional slippage per side default to 10 and 5 basis points respectively.
- No real or broker-paper orders are sent. No shorting or leverage.

## Limitations
- **Critical**: Local SQLite on Streamlit Community Cloud is ephemeral. Virtual balance may reset after app restart or redeploy; export CSV. For reliable 30-day testing, use Supabase/Postgres and a background scheduled worker rather than depending on a browser tab.
- If browser is closed or app sleeps, decisions are missed. The next open page will resume from the latest candle, not reconstruct real-time fills.
- Refresh is polling, not a WebSocket. API rate limits and quote staleness can pause updates.
- The model is retrained on rolling historical data and has not been validated for profitable live trading. Bid/ask and additional fees/slippage are modeled, but actual execution may differ.
- The 'simulator.py' module provides the research model; historical simulations are not used to overwrite the virtual account.
