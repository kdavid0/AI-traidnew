"""Intraday Stock Prediction Lab: replace your repository's app.py with this file.
Requires existing engine.py and alpaca_data.py, and requests in requirements.txt.
"""
import streamlit as st
import plotly.graph_objects as go
from engine import SYMBOLS, download, evaluate
from alpaca_data import get_bars

st.set_page_config(page_title='Intraday Stock Prediction Lab', page_icon='📈', layout='wide')
st.title('📈 Intraday Stock Prediction Lab')
st.caption('Experimental research dashboard. No broker orders. Predictions are not validated trading advice.')

with st.sidebar:
    st.header('Market data')
    symbol = st.selectbox('Stock / ETF', SYMBOLS, index=0)
    source = st.selectbox('Data provider', ['Alpaca IEX (paper keys)', 'Yahoo Finance', 'Alpaca SIP (subscription)'])
    horizon = st.selectbox('Prediction horizon', [3, 6, 12], index=1,
                           format_func=lambda n: f'{n * 5} minutes')
    threshold = st.number_input('Target rise (%)', min_value=0.05, max_value=5.0,
                                value=0.30, step=0.05) / 100
    cutoff = st.slider('Minimum signal probability (%)', 50, 95, 60) / 100
    fee = st.number_input('Fee per side (basis points)', min_value=0.0,
                          max_value=100.0, value=2.0, step=1.0)
    slip = st.number_input('Slippage per side (basis points)', min_value=0.0,
                           max_value=100.0, value=3.0, step=1.0)
    st.button('🔄 Refresh market data', use_container_width=True)
    st.caption('Each selection or refresh fetches data and reruns the model. This is not a continuous live stream.')

try:
    with st.spinner('Loading market data and evaluating historical signals...'):
        if source.startswith('Alpaca'):
            key = st.secrets.get('ALPACA_API_KEY', '')
            secret = st.secrets.get('ALPACA_SECRET_KEY', '')
            if not key or not secret:
                st.error('Missing Alpaca credentials. Add ALPACA_API_KEY and ALPACA_SECRET_KEY in Streamlit app settings → Secrets.')
                st.stop()
            feed = 'sip' if 'SIP' in source else 'iex'
            raw = get_bars(symbol, key, secret, feed=feed)
        else:
            raw = download(symbol)
        metrics, trades, test, latest = evaluate(raw, horizon, threshold, fee, slip, cutoff)
except Exception as exc:
    st.error(f'Unable to load or analyze data: {exc}')
    st.info('Check your Streamlit Secrets, Alpaca subscription/feed permissions, and GitHub requirements.txt. Try Yahoo Finance as a fallback.')
    st.stop()

st.info(f'Data source: **{source}** · Latest available bar: **{latest["time"]}** (New York time). '
        'Free IEX is exchange-limited. Prices may be delayed or the newest candle incomplete.')
st.warning('Research prototype only: probabilities are uncalibrated, and historical fills assume idealized candle-close execution. '
           'Do not trade real money based on these signals without realistic validation.')

c1, c2, c3, c4 = st.columns(4)
c1.metric('Last available close', f'${latest["price"]:,.2f}')
c2.metric(f'P(rise ≥ {threshold:.2%} in {horizon*5} min)', f'{latest["probability"]:.1%}')
c3.metric('Research signal', 'CANDIDATE' if latest['signal'] else 'NO TRADE')
c4.metric('Holdout ROC AUC', f'{metrics["auc"]:.3f}' if metrics['auc'] is not None else 'N/A')

fig = go.Figure()
fig.add_trace(go.Scatter(x=test.index, y=test.close, mode='lines', name='Holdout close'))
fig.update_layout(title=f'{symbol}: out-of-sample price history', xaxis_title='New York time',
                  yaxis_title='Price (USD)', height=380)
st.plotly_chart(fig, use_container_width=True)

st.subheader('Backtest results')
cols = st.columns(4)
cols[0].metric('Test bars', f'{metrics["test_bars"]:,}')
cols[1].metric('Target base rate', f'{metrics["base_rate"]:.1%}')
cols[2].metric('Trades', str(metrics['trades']))
cols[3].metric('Win rate after costs', f'{metrics["win_rate"]:.1%}' if metrics['win_rate'] is not None else 'N/A')
cols = st.columns(3)
cols[0].metric('Mean net return/trade', f'{metrics["average_net_return"]:.2%}' if metrics['average_net_return'] is not None else 'N/A')
cols[1].metric('Compounded trade return', f'{metrics["compounded_trade_return"]:.2%}' if metrics['compounded_trade_return'] is not None else 'N/A')
cols[2].metric('Max trade-equity drawdown', f'{metrics["max_drawdown"]:.2%}' if metrics['max_drawdown'] is not None else 'N/A')
st.caption(f'Train bars: {metrics["train_bars"]:,} · Classification accuracy: {metrics["accuracy_at_50"]:.1%} · '
           f'Brier score: {metrics["brier"]:.3f}. Fees and slippage applied to entry and exit. '
           'Simulated performance is not a live account return.')

st.subheader('Historical research trades')
st.dataframe(trades, use_container_width=True)
st.download_button('Download trades CSV', data=trades.to_csv(index=False),
                   file_name=f'{symbol}_research_trades.csv', mime='text/csv')
st.caption('Next improvements: walk-forward testing, next-bar-open execution, bid/ask spreads, probability calibration, and paper trading.')
