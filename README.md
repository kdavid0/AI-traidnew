# AI Trading Live Monitor

Streamlit dashboard for US stocks, gold ETFs (GLD and IAU), and Bitcoin (BTC/USD). The page reruns every **15 seconds**, downloading Alpaca 5-minute historical bars and updating the model. It is **not** WebSocket streaming or real-time tick quotes. Signals should only change when new completed bars are available.

## Deploy to your existing GitHub/Streamlit website
1. Extract the ZIP. Upload `app.py`, `engine.py`, `data.py`, `requirements.txt`, and `README.md` to the **root** of your existing GitHub repository. Replace the existing files of the same names. Upload `.streamlit/config.toml` if you want the dark theme.
2. You may leave the old `alpaca_data.py` and `crypto_data.py` in GitHub; this version does not use them. Optionally delete those two old files later.
3. Keep your Streamlit entrypoint as `app.py`.
4. Keep your existing keys in Streamlit App Settings > Secrets (not GitHub):

   ALPACA_API_KEY = "YOUR_PAPER_KEY_ID"
   ALPACA_SECRET_KEY = "YOUR_PAPER_SECRET"

5. Wait for Streamlit to redeploy. Select NVDA, GLD or BTC/USD. Leave the auto-refresh toggle on.

## Details and caveats
- **15-second refresh** is page polling, not a streaming WebSocket. Every refresh downloads approximately 35 days of 5-minute bars, potentially multiple API pages. This is inefficient and can trigger free-tier request limits. Turn off auto-refresh if rate limited. Production systems should cache history and request only recent incremental bars.
- The price shown is the **last completed five-minute candle close**, not a live last-traded quote. The data may lag the market by 5+ minutes. The page shows the bar timestamp.
- IEX real-time coverage is limited to IEX exchange. SIP needs an appropriate Alpaca subscription. Crypto uses Alpaca's US crypto bars endpoint; no broker orders are submitted.
- Gold is represented by US-listed ETFs GLD and IAU, not spot XAU/USD.
- The classifier retrains each refresh; probability estimates are not calibrated. Historical testing uses idealized same-close fills, not executable trades. No validated profitability claim.
- Never put Alpaca secrets into your GitHub files.
