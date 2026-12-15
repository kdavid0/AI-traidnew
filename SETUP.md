# Upgrade your existing website to Alpaca intraday data

1. Create an Alpaca account and API key.
2. In Streamlit Community Cloud, open your app's settings > Secrets and save:

   ALPACA_API_KEY = "your-key-id"
   ALPACA_SECRET_KEY = "your-secret-key"

3. In your GitHub repository, upload `alpaca_data.py` alongside `app.py` and `engine.py`.
4. Edit `requirements.txt`, add this line, and commit: `requests>=2.31`
5. Edit `app.py`:
   a. Under `from engine import SYMBOLS,download,evaluate`, add `from alpaca_data import get_bars`.
   b. Under `symbol=st.selectbox(...)`, add:

      source=st.selectbox('Market data source',['Yahoo Finance','Alpaca IEX','Alpaca SIP'])
      st.button('Refresh data')

   c. Replace the existing `raw=download(symbol)` line with:

      if source.startswith('Alpaca'):
          feed='sip' if source=='Alpaca SIP' else 'iex'
          raw=get_bars(symbol,st.secrets['ALPACA_API_KEY'],st.secrets['ALPACA_SECRET_KEY'],feed)
      else:
          raw=download(symbol)

6. Commit. Your deployed website will rebuild. Select Alpaca IEX, then click Refresh data for new bars.

Note: The new file retrieves Alpaca 5-minute bars on refresh; it is not continuous WebSocket streaming. The free IEX feed is not all-exchange consolidated data. SIP requires a suitable subscription. The existing backtest uses optimistic close fills and is not validated for live trading. Never commit API keys to GitHub.
