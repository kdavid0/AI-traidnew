import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from engine import SYMBOLS,download,evaluate
st.set_page_config(page_title='Intraday Research Lab',layout='wide')
st.title('Intraday Stock Prediction Lab')
st.caption('Research and paper-trading only. No live orders. Data may be delayed; last bar may be incomplete.')
with st.sidebar:
    symbol=st.selectbox('Stock / ETF',SYMBOLS,index=0)
    horizon=st.selectbox('Prediction horizon', [3,6,12],index=1,format_func=lambda x:f'{x*5} minutes')
    threshold=st.number_input('Target rise (%)',0.05,5.0,0.3,0.05)/100
    cutoff=st.slider('Signal probability cutoff (%)',50,95,60)/100
    fee=st.number_input('Fee per side (basis points)',0.,100.,2.,1.)
    slip=st.number_input('Slippage per side (basis points)',0.,100.,3.,1.)
    st.caption('5-minute Yahoo Finance history is typically limited to recent weeks. The model uses a chronological holdout.')
try:
    with st.spinner('Loading market data and evaluating...'):
        raw=download(symbol)
        metrics,trades,test,latest=evaluate(raw,horizon,threshold,fee,slip,cutoff)
except Exception as exc:
    st.error(f'Unable to run analysis: {exc}')
    st.stop()
st.warning('Educational prototype. Probability is not calibrated or proven predictive. Backtest uses idealized candle-close fills and can overstate results.')
a,b,c,d=st.columns(4)
a.metric('Last available price',f'${latest["price"]:,.2f}')
b.metric('Estimated target-rise probability',f'{latest["probability"]:.1%}')
c.metric('Signal', 'RESEARCH' if latest['signal'] else 'NO TRADE')
d.metric('Holdout ROC AUC', 'N/A' if metrics['auc'] is None else f'{metrics["auc"]:.3f}')
st.caption(f'Latest candle: {latest["time"]}. Probability is for a rise of at least {threshold:.2%} over {horizon*5} minutes.')
fig=go.Figure()
fig.add_trace(go.Scatter(x=test.index,y=test.close,name='Test-period close'))
fig.update_layout(title='Out-of-sample price history',xaxis_title='New York time',yaxis_title='Price',height=350)
st.plotly_chart(fig,use_container_width=True)
st.subheader('Chronological holdout results')
cols=st.columns(4)
cols[0].metric('Test bars',str(metrics['test_bars']))
cols[1].metric('Target base rate',f'{metrics["base_rate"]:.1%}')
cols[2].metric('Trades',str(metrics['trades']))
cols[3].metric('Net win rate','N/A' if metrics['win_rate'] is None else f'{metrics["win_rate"]:.1%}')
cols=st.columns(3)
cols[0].metric('Mean net return/trade','N/A' if metrics['average_net_return'] is None else f'{metrics["average_net_return"]:.2%}')
cols[1].metric('Compounded trade return','N/A' if metrics['compounded_trade_return'] is None else f'{metrics["compounded_trade_return"]:.2%}')
cols[2].metric('Max trade-equity drawdown','N/A' if metrics['max_drawdown'] is None else f'{metrics["max_drawdown"]:.2%}')
st.caption(f'Train bars: {metrics["train_bars"]}. Classification accuracy at 50%: {metrics["accuracy_at_50"]:.1%}. Brier score: {metrics["brier"]:.3f}. Net returns subtract fees and slippage on entry and exit. No stops, leverage, short selling, position sizing, or overnight holds.')
st.subheader('Backtested trades')
st.dataframe(trades,use_container_width=True)
st.download_button('Download trade log CSV',trades.to_csv(index=False).encode(),file_name=f'{symbol}_backtest.csv',mime='text/csv')
st.subheader('What to validate next')
st.write('Use paid, timestamped intraday data; walk-forward retraining; realistic bid/ask fills; benchmark against buy-and-hold and simple rules; paper trade for several weeks before risking capital.')
