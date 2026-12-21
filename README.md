# Tesla Adaptive Ridge live paper simulator (10 minutes)

## Deploy
Upload `app.py`, `engine.py`, `data_sources.py`, `trader.py`, `requirements.txt` to a new GitHub repo or replace corresponding files in your Tesla Streamlit repo. In Streamlit Cloud set Secrets:

```toml
APCA_API_KEY_ID = "your_alpaca_key"
APCA_API_SECRET_KEY = "your_alpaca_secret"
```

Run `streamlit run app.py`. Keep the dashboard open. Polling is every five seconds **while the session is active**; this is not an always-on execution service. Uses Alpaca IEX latest trade (not NBBO), and completed five-minute bars for adaptive Ridge. One decision per ten-minute exchange-clock slot, ten-minute virtual holding time, one open position at a time, 25% allocation, 30 bps total cost, and an extra 1.2% required expected-return margin. No real orders or brokerage trading endpoint is used.

The model retrains on the latest 32 mature observations using Ridge alpha 0.1 and recency factor 0.7. The forecast horizon is two 5-minute bars (10 minutes). Polling faster does not create new model information faster than 5-minute candles.

**Limitations:** Live IEX trades may be delayed/stale and not executable; 5-second refresh is polling, not a real-time consolidated feed. A late page refresh can cause late entry/exit. The app cannot trade when closed, asleep, or disconnected. SQLite stored on Streamlit Cloud may disappear after restart or redeploy; use durable external storage and an always-on worker for reliable unattended evaluation. A closed market results in no trades. No guaranteed profit. Keep credentials out of GitHub.
