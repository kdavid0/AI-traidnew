import streamlit as st
import pandas as pd
from data_sources import fetch_bars
from engine import dataset,predict_rolling,backtest
st.set_page_config(page_title='Tesla Adaptive Ridge | 30-Min Research',layout='wide')
st.title('Tesla Adaptive Ridge | 30-minute forecast')
st.warning('Research-only paper simulation. The parameters below were identified retrospectively in a small experiment and are not proven profitable.')
with st.sidebar:
    capital=st.number_input('Starting virtual balance ($)',100.,100000.,1000.,100.)
    cost=st.number_input('Round-trip trading costs (bps)',0.,200.,30.,5.)
    st.caption('Adaptive model: 32-bar training window, Ridge alpha 0.1, recency weight 0.7, required edge 1.2%, position allocation 25%.')
try:key=st.secrets['ALPACA_API_KEY'];secret=st.secrets['ALPACA_SECRET_KEY']
except Exception:st.error('Add ALPACA_API_KEY and ALPACA_SECRET_KEY to Streamlit Secrets.');st.stop()
try:
    frames=fetch_bars(key,secret)
    bars=frames['TSLA'];d=dataset(bars)
    pred=predict_rolling(d,32,.1,.7)
    if len(pred)<50:raise ValueError('Insufficient prediction history for evaluation.')
    # Show a separate chronological final fifth; parameters were previously chosen using other data.
    split=int(len(pred)*.8);holdout=pred.iloc[split:].copy()
    ending,trades=backtest(bars,holdout,capital,cost,.012,.25)
except Exception as e:st.error(f'Unable to evaluate: {e}');st.stop()
a,b,c=st.columns(3)
a.metric('Starting balance',f'${capital:,.2f}')
b.metric('Final balance',f'${ending:,.2f}',f'{(ending/capital-1)*100:+.2f}%')
c.metric('Executed simulated trades',len(trades))
st.caption(f'Historical TSLA IEX 5-minute bars: {len(bars)}. Holdout predictions: {len(holdout)}. Signals are evaluated using future outcomes, but trades use the next bar open. No live orders.')
st.subheader('Holdout prediction quality')
valid=holdout.dropna(subset=['actual_return']);st.metric('Return MAE',f'{(valid.predicted_return-valid.actual_return).abs().mean()*100:.3f}%')
st.dataframe(holdout.tail(100),use_container_width=True)
st.download_button('Download predictions',holdout.to_csv(index=False),'tsla_adaptive_predictions.csv','text/csv')
if not trades.empty:
 st.line_chart(trades.set_index('exit_time').balance)
 st.dataframe(trades,use_container_width=True)
 st.download_button('Download trades',trades.to_csv(index=False),'tsla_adaptive_trades.csv','text/csv')
else:st.info('No trades met the required expected-return threshold on this holdout. Remaining in cash is not evidence of predictive accuracy.')
