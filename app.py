import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from streamlit_autorefresh import st_autorefresh
from market import candles,quote
from model import latest_prediction
from account import apply,settle,state,reset

st.set_page_config(page_title='Bitcoin Live AI Paper Trader',page_icon='₿',layout='wide')
st.title('₿ Bitcoin Live AI Paper Trader')
st.caption('5-second live quote refresh · 1-minute BUY / SELL / HOLD decisions · $1,000 virtual account · forward accuracy KPIs')
with st.sidebar:
    initial=st.number_input('Initial virtual deposit ($)',100.,100000.,1000.,100.)
    buy_threshold=st.slider('BUY if probability ≥ (%)',50,90,65)/100
    sell_threshold=st.slider('SELL if probability ≤ (%)',10,50,35)/100
    fee=st.number_input('Fee per side (bps)',0.,100.,10.,1.)
    slip=st.number_input('Extra slippage per side (bps)',0.,100.,5.,1.)
    auto=st.toggle('Refresh every 5 seconds',True)
    st.button('Refresh now')
    if st.button('Reset virtual account'):
        reset();st.rerun()
    st.caption('Changing deposit affects only a newly reset account. This is not connected to broker execution.')
if auto: st_autorefresh(interval=5000,key='live_refresh')
try:
    key=st.secrets['ALPACA_API_KEY'];secret=st.secrets['ALPACA_SECRET_KEY']
except Exception:
    st.error('Add your Alpaca paper keys to Streamlit Secrets (ALPACA_API_KEY and ALPACA_SECRET_KEY).')
    st.stop()
try:
    q=quote(key,secret)
except Exception as e:
    st.error(f'Live quote unavailable: {e}. No trades executed.')
    st.stop()
st.success(f'BTC/USD live bid **${q["bid"]:,.2f}** · ask **${q["ask"]:,.2f}** · quote time {q["time"]}')
try:
    raw=candles(key,secret)
    settle(raw)
    wallet,ledger=state()
    pred=latest_prediction(raw)
    # Bar timestamp marks the START of the minute; completion is +60s.
    bar_end=pred['candle']+pd.Timedelta(minutes=1)
    delay=(pd.Timestamp.now(tz='UTC')-bar_end).total_seconds()
    action='BUY' if pred['prob']>=buy_threshold else ('SELL' if pred['prob']<=sell_threshold else 'HOLD')
    if -3<=delay<=45:
        wallet,ledger=apply(pred,action,q,initial,fee,slip)
    else:
        st.warning(f'No new trade: latest completed model candle ended {delay:.0f} seconds ago. Must be within 45 seconds of completion. Waiting for fresh data.')
except Exception as e:
    st.error(f'Model/account update paused: {e}')
    st.stop()
if wallet is None:
    st.info('Virtual account will initialize when a sufficiently fresh prediction is available.')
    cash,btc,original=initial,0.,initial
else: cash,btc,original=wallet
value=cash+btc*q['bid']*(1-(fee+slip)/10000)
a,b,c,d=st.columns(4)
a.metric('Virtual liquidation value',f'${value:,.2f}',f'{value/original-1:+.2%}')
b.metric('USD cash',f'${cash:,.2f}')
c.metric('BTC held',f'{btc:.7f}')
d.metric('Latest decision',action)
st.caption(f'Last model candle: {pred["candle"]} UTC · Probability next minute UP: {pred["prob"]:.1%} · Candle completion lag: {delay:.0f}s · Training bars: {pred["training_bars"]}')
st.subheader('Forward prediction accuracy')
finished=ledger[ledger.actual_up.notna()] if len(ledger) else ledger
buy_signals=finished[finished.decision=='BUY'] if len(finished) else finished
x,y,z,w=st.columns(4)
x.metric('Completed forecasts',len(finished))
y.metric('Directional accuracy',f'{finished.correct.mean():.1%}' if len(finished) else 'Pending')
z.metric('Buy signal precision',f'{buy_signals.actual_up.mean():.1%}' if len(buy_signals) else 'No completed buys')
w.metric('Brier score',f'{((finished.probability-finished.actual_up)**2).mean():.3f}' if len(finished) else 'Pending')
if len(finished):
    st.caption(f'Observed up frequency: {finished.actual_up.mean():.1%}. Always-predict-majority baseline accuracy: {max(finished.actual_up.mean(),1-finished.actual_up.mean()):.1%}. Compare with model accuracy. Precision uses BUY decisions only.')
if len(ledger):
    ordered=ledger.sort_values('candle')
    fig=go.Figure(go.Scatter(x=ordered.candle,y=ordered.equity,name='Virtual account equity',mode='lines'))
    fig.update_layout(title='Virtual account value at decision times',height=350,xaxis_title='UTC',yaxis_title='USD')
    st.plotly_chart(fig,use_container_width=True)
st.subheader('Trading and prediction log')
st.dataframe(ledger,use_container_width=True)
st.download_button('Download CSV',ledger.to_csv(index=False),file_name='btc_live_trades_accuracy.csv',mime='text/csv')
st.warning('Local SQLite storage is not durable on Streamlit Community Cloud. It can reset after a restart or redeploy; export your CSV. The app must stay open to generate decisions. No real or Alpaca paper orders are placed.')
st.caption('Decision thresholds 65%/35% are test assumptions, not validated optimal values. Bid/ask spread and configurable costs are applied to simulated fills. One-minute prediction quality has not been established.')
