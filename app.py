import streamlit as st
import plotly.graph_objects as go
from streamlit_autorefresh import st_autorefresh
from data import SYMBOLS,bars
from engine import predict

st.set_page_config(page_title='AI Trading Live Monitor',page_icon='📈',layout='wide')
st.title('📈 AI Trading Live Monitor')
st.caption('15-second auto-refresh of the page; 5-minute completed candles for model signals. Research only, no orders.')
with st.sidebar:
    symbol=st.selectbox('Asset',SYMBOLS)
    feed=st.selectbox('US stock feed',['iex','sip'],help='IEX is exchange-limited. SIP requires paid entitlement.')
    horizon=st.selectbox('Forecast horizon',[3,6,12],index=1,format_func=lambda n:f'{n*5} minutes')
    target=st.number_input('Target price rise (%)',0.05,5.0,0.30,0.05)/100
    cutoff=st.slider('Signal probability threshold (%)',50,95,60)/100
    fee=st.number_input('Fees per side (bps)',0.,100.,2.,1.)
    slip=st.number_input('Slippage per side (bps)',0.,100.,3.,1.)
    auto=st.toggle('Auto-refresh every 15 seconds',value=True)
    st.button('🔄 Refresh now')
    st.caption('Auto-refresh consumes provider API requests. Disable if rate limited.')
if auto: st_autorefresh(interval=15000,key='refresh_clock')
crypto=symbol=='BTC/USD'
try:
    key=st.secrets.get('ALPACA_API_KEY','')
    secret=st.secrets.get('ALPACA_SECRET_KEY','')
except Exception:
    key=secret=''
try:
    with st.spinner('Loading latest completed 5-minute bars...'):
        raw=bars(symbol,key,secret,feed=feed)
        latest,test,trades,metrics=predict(raw,horizon,target,cutoff,fee,slip,crypto)
except Exception as e:
    st.error(f'Unable to update: {e}')
    st.info('Check Streamlit Secrets for Alpaca keys, your selected market feed, and API limits. Bitcoin does not require Alpaca keys.')
    st.stop()
st.info(f'Asset: **{symbol}** | Feed: **{"Alpaca crypto" if crypto else "Alpaca " + feed.upper()}** | Latest completed bar: **{latest["time"]}** (New York time)')
st.warning('The 15-second timer checks for updated 5-minute bars. It does not provide tick-by-tick quotes. Predictions are uncalibrated and the backtest uses optimistic same-close fills.')
a,b,c,d=st.columns(4)
a.metric('Last completed 5m close',f'${latest["price"]:,.2f}')
b.metric(f'P(rise ≥ {target:.2%} in {horizon*5}m)',f'{latest["prob"]:.1%}')
c.metric('Research signal','CANDIDATE' if latest['prob']>=cutoff else 'NO TRADE')
d.metric('Holdout ROC AUC',f'{metrics["auc"]:.3f}' if metrics['auc'] is not None else 'N/A')
fig=go.Figure(go.Scatter(x=test.index,y=test.close,mode='lines',name='Holdout close'))
fig.update_layout(title=f'{symbol}: historical holdout prices',xaxis_title='New York time',yaxis_title='USD',height=360)
st.plotly_chart(fig,use_container_width=True)
st.subheader('Historical research backtest')
a,b,c,d=st.columns(4)
a.metric('Test bars',metrics['test_bars'])
b.metric('Trades',metrics['trades'])
c.metric('Win rate',f'{metrics["win_rate"]:.1%}' if metrics['win_rate'] is not None else 'N/A')
d.metric('Mean net return/trade',f'{metrics["avg_net"]:.2%}' if metrics['avg_net'] is not None else 'N/A')
st.dataframe(trades,use_container_width=True)
st.download_button('Download trade log',trades.to_csv(index=False),file_name=f'{symbol.replace("/","-")}_trades.csv',mime='text/csv')
