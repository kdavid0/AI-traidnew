import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from streamlit_autorefresh import st_autorefresh
from bitcoin_data import get_bitcoin_bars
from engine import predict
from tracker import record,settle,report

st.set_page_config(page_title='Bitcoin Prediction Accuracy Tracker',page_icon='₿',layout='wide')
st.title('₿ Bitcoin AI Prediction & Accuracy Tracker')
st.caption('BTC/USD only · 1-minute candles · forecast horizons: 3, 5, 15, 30, 60 minutes · research only')
with st.sidebar:
    horizon=st.selectbox('Forecast horizon (minutes)',[3,5,15,30,60],index=3)
    target=st.number_input('Target increase (%)',min_value=0.01,max_value=5.0,value=0.30,step=0.05)/100
    cutoff=st.slider('Research signal threshold (%)',50,95,60)/100
    fee=st.number_input('Fees per side (basis points)',0.,100.,2.,1.)
    slip=st.number_input('Slippage per side (basis points)',0.,100.,3.,1.)
    auto=st.toggle('Refresh every 15 seconds',value=True)
    st.button('Refresh now')
    st.caption('Predictions are recorded at most once per new 1-minute candle for the selected settings.')
if auto: st_autorefresh(interval=15000,key='btc_refresh')

@st.cache_data(ttl=55,show_spinner=False)
def cached_bars():
    return get_bitcoin_bars(days=10)

@st.cache_data(ttl=55,show_spinner=False)
def cached_prediction(data,horizon,target,cutoff,fee,slip):
    return predict(data,horizon,target,cutoff,fee,slip,crypto=True)

try:
    with st.spinner('Fetching Bitcoin candles and calculating model...'):
        raw=cached_bars()
        latest,test,trades,metrics=cached_prediction(raw,horizon,target,cutoff,fee,slip)
        # Ledger only records predictions from actual fetched bars, never fabricated prices.
        # Record the forecast before settlement. First forecast begins when the app runs.
        record(raw.index[-1],horizon,target,latest['prob'],latest['price'])
        settle(raw.close)
        ledger=report()
except Exception as e:
    st.error(f'Unable to load Bitcoin predictions: {e}')
    st.stop()

st.info(f'Last completed candle: **{latest["time"]}** (UTC). Displayed price is a 1-minute candle close, not a live quote.')
st.warning('Experimental predictions. Historical results assume idealized candle-close fills; forward tracking is observational, not an executable trading strategy.')
a,b,c,d=st.columns(4)
a.metric('BTC/USD last close',f'${latest["price"]:,.2f}')
b.metric(f'P(rise ≥ {target:.2%} in {horizon}m)',f'{latest["prob"]:.1%}')
c.metric('Research signal','CANDIDATE' if latest['prob']>=cutoff else 'NO TRADE')
d.metric('Holdout ROC AUC',f'{metrics["auc"]:.3f}' if metrics['auc'] is not None else 'N/A')
fig=go.Figure(go.Scatter(x=test.index,y=test.close,mode='lines',name='Historical BTC close'))
fig.update_layout(title='Bitcoin historical holdout price',height=350,xaxis_title='UTC',yaxis_title='USD')
st.plotly_chart(fig,use_container_width=True)
st.subheader('Historical backtest (idealized)')
a,b,c=st.columns(3)
a.metric('Backtested trades',metrics['trades'])
b.metric('Net win rate',f'{metrics["win_rate"]:.1%}' if metrics['win_rate'] is not None else 'N/A')
c.metric('Average net return/trade',f'{metrics["avg_net"]:.2%}' if metrics['avg_net'] is not None else 'N/A')
st.subheader('Forward prediction accuracy tracker')
st.caption('New predictions are logged when the app is visited and refreshed. A prediction is correct if the BTC close at its exact forecast horizon is at least the chosen target above entry. No future prices are used to make the prediction.')
selected=ledger[(ledger.horizon==horizon)&((ledger.target-target).abs()<1e-9)] if len(ledger) else ledger
finished=selected[selected.outcome.notna()] if len(selected) else selected
p1,p2,p3=st.columns(3)
p1.metric('Predictions recorded',len(selected))
p2.metric('Completed predictions',len(finished))
p3.metric('Observed target-hit rate',f'{finished.outcome.mean():.1%}' if len(finished) else 'Pending')
if len(finished):
    predicted=(finished.probability>=0.5).astype(int)
    st.metric('Forward classification accuracy (50% cutoff)',f'{(predicted==finished.outcome.astype(int)).mean():.1%}')
    st.metric('Forward Brier score',f'{((finished.probability-finished.outcome)**2).mean():.3f}')
if len(finished):
    baseline=finished.outcome.mean()
    st.caption(f'Observed event frequency: {baseline:.1%}. Compare predicted probabilities to this baseline; high classification accuracy alone is not proof of an edge.')
st.dataframe(selected[['bar_time','horizon','probability','entry_price','due_time','actual_price','actual_return','outcome']],use_container_width=True)
st.download_button('Download all prediction records (CSV)',ledger.to_csv(index=False),file_name='bitcoin_predictions.csv',mime='text/csv')
st.error('Storage limitation: this prototype saves predictions in local SQLite, which may be erased when Streamlit Community Cloud restarts or redeploys. Download CSV regularly. A persistent database is needed for reliable 30-day tracking.')
