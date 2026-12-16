import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from streamlit_autorefresh import st_autorefresh
from market import minute_bars,latest_quote
from simulator import simulate
from live_account import process,reset

st.set_page_config(page_title='Bitcoin Live 5s Paper Monitor',page_icon='₿',layout='wide')
st.title('₿ Bitcoin Live Data + $1,000 Virtual Trader')
st.caption('Live BTC/USD bid/ask check every 5 seconds; AI BUY/SELL decision after each new completed 1-minute candle. No broker orders.')
with st.sidebar:
    initial=st.number_input('Virtual starting balance (USD)',100.,100000.,1000.,100.)
    cutoff=st.slider('BUY probability threshold (%)',40,70,50)/100
    fee=st.number_input('Fee per side (bps)',0.,100.,10.,1.)
    slip=st.number_input('Additional slippage per side (bps)',0.,100.,5.,1.)
    auto=st.toggle('Auto-refresh every 5 seconds',value=True)
    st.button('Refresh now')
    st.caption('The account uses the initial balance when first created. To change it, reset the account.')
    if st.button('Reset virtual account',type='secondary'):
        reset();st.rerun()
if auto: st_autorefresh(interval=5000,key='live_5sec')
try:
    key=st.secrets['ALPACA_API_KEY'];secret=st.secrets['ALPACA_SECRET_KEY']
except Exception:
    st.error('Add ALPACA_API_KEY and ALPACA_SECRET_KEY to Streamlit app Secrets. Never upload keys to GitHub.')
    st.stop()
try:
    quote=latest_quote(key,secret)
except Exception as e:
    st.error(f'Live quote unavailable; virtual account was not updated: {e}')
    st.stop()
st.success(f'Live Alpaca BTC/USD quote: bid ${quote["bid"]:,.2f} · ask ${quote["ask"]:,.2f} · quote time {quote["time"]}')
@st.cache_data(ttl=55,show_spinner=False)
def model_results(raw,fee,slip,cutoff):
    return simulate(raw,1000.,fee,slip,cutoff)

try:
    raw=minute_bars(key,secret)
    # Reuse existing research classifier. Only its most recent decision is applied to the virtual account.
    metrics,history,test=model_results(raw,fee,slip,cutoff)
    latest=test.iloc[-1]
    candle=test.index[-1]
    # Ensure latest training bar is recent. Avoid trading on stale history or historical model results.
    age=(pd.Timestamp.now(tz='UTC')-candle).total_seconds()
    if age>600 or age<0: raise ValueError(f'Latest model candle is too old ({age:.0f}s); waiting for fresh bars')
    if age>120:
        st.warning(f'Model uses a delayed candle ({age:.0f} seconds old). A decision may be late; this is not execution-grade live trading.')
    action=str(latest.decision)
    account,ledger=process(candle,action,float(latest.prob_up),quote,initial,fee,slip)
except Exception as e:
    st.error(f'Model/account update paused: {e}')
    st.stop()
cash,btc,original=account
liquidation=cash+btc*quote['bid']*(1-(fee+slip)/10000)
a,b,c,d=st.columns(4)
a.metric('Live bid',f'${quote["bid"]:,.2f}')
b.metric('Virtual liquidation value',f'${liquidation:,.2f}',f'{liquidation/original-1:+.2%}')
c.metric('Virtual USD cash',f'${cash:,.2f}')
d.metric('Virtual BTC held',f'{btc:.7f}')
st.info(f'Latest completed candle: **{candle}** UTC · AI decision: **{action}** · P(next minute up): **{float(latest.prob_up):.1%}** · Logged decisions: **{len(ledger)}**')
st.warning('The 5-second refresh updates the quote, NOT the prediction every 5 seconds. Decisions are made once per new 1-minute candle. This is a virtual account in local storage, not an Alpaca paper account.')
if len(ledger):
    fig=go.Figure(go.Scatter(x=ledger.candle.iloc[::-1],y=ledger.equity.iloc[::-1],name='Virtual equity',mode='lines'))
    fig.update_layout(title='Virtual account history (at decision times)',height=350,xaxis_title='UTC',yaxis_title='USD')
    st.plotly_chart(fig,use_container_width=True)
st.subheader('Recorded minute decisions')
st.dataframe(ledger,use_container_width=True)
st.download_button('Download virtual trading log CSV',ledger.to_csv(index=False),file_name='btc_live_virtual_log.csv',mime='text/csv')
st.error('Storage warning: Streamlit Community Cloud may erase this local virtual account on restart/redeploy. Export the CSV frequently. A durable database and scheduled worker are required for unattended long-term tracking.')
st.caption('Bid/ask quotes are used for simulated fills, with additional fee/slippage assumptions. Quotes can change between refreshes. The model is research-grade, retrained from rolling historical bars, and has not demonstrated profitable trading.')
