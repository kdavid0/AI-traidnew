import streamlit as st
import plotly.graph_objects as go
from engine import SYMBOLS, download, evaluate
from alpaca_data import get_bars
from crypto_data import get_crypto_bars

st.set_page_config(page_title='AI Stock Trading Research',page_icon='📈',layout='wide')
st.title('📈 AI Stock Trading Research Dashboard')
st.caption('Paper research only. No real or simulated broker orders are submitted.')
with st.sidebar:
    st.header('Settings')
    symbol = st.selectbox('Stock / ETF', SYMBOLS)
    is_crypto = symbol == 'BTC/USD'
    if is_crypto:
        st.info('Bitcoin uses Alpaca crypto bars, 24/7 including weekends.')
        source = 'Alpaca Crypto'
    else:
        source = st.selectbox('Market data source', ['Alpaca IEX (paper keys)','Yahoo Finance','Alpaca SIP (subscription)'])
    horizon = st.selectbox('Prediction horizon', [3,6,12], index=1, format_func=lambda x:f'{x*5} minutes')
    threshold = st.number_input('Target rise (%)',0.05,5.0,0.30,0.05)/100
    cutoff = st.slider('Signal probability threshold (%)',50,95,60)/100
    fee = st.number_input('Fee per side (basis points)',0.,100.,2.,1.)
    slip = st.number_input('Slippage per side (basis points)',0.,100.,3.,1.)
    st.button('🔄 Refresh market data',use_container_width=True)
    st.caption('Refreshes on button click or any setting change. Not a streaming feed.')
try:
    with st.spinner('Fetching prices and evaluating model...'):
        if is_crypto:
            raw = get_crypto_bars(symbol)
        elif source.startswith('Alpaca'):
            try:
                key = st.secrets.get('ALPACA_API_KEY','')
                secret = st.secrets.get('ALPACA_SECRET_KEY','')
            except Exception:
                key = secret = ''
            if not key or not secret:
                st.error('Add ALPACA_API_KEY and ALPACA_SECRET_KEY in Streamlit app settings → Secrets.')
                st.stop()
            raw = get_bars(symbol,key,secret,'sip' if 'SIP' in source else 'iex')
        else:
            raw = download(symbol)
        metrics,trades,test,latest = evaluate(raw,horizon,threshold,fee,slip,cutoff,continuous=is_crypto)
except Exception as exc:
    st.error(f'Unable to load/analyze data: {exc}')
    st.info('Check your Alpaca API keys, data subscription and market availability. Try Yahoo Finance as a fallback.')
    st.stop()
st.info(f'**Source:** {source} | **Latest available bar:** {latest["time"]} (New York time). Bitcoin trades 24/7; GLD and IAU trade on stock exchange schedules. IEX equity prices are exchange-limited.')
st.warning('Experimental probability estimates; not calibrated or validated for real-money trading. Backtest uses idealized candle-close fills and may overstate returns.')
a,b,c,d = st.columns(4)
a.metric('Last available close',f'${latest["price"]:,.2f}')
b.metric(f'P(rise ≥ {threshold:.2%} in {horizon*5}m)',f'{latest["probability"]:.1%}')
c.metric('Research signal','CANDIDATE' if latest['signal'] else 'NO TRADE')
d.metric('Holdout ROC AUC',f'{metrics["auc"]:.3f}' if metrics['auc'] is not None else 'N/A')
fig = go.Figure()
fig.add_trace(go.Scatter(x=test.index,y=test.close,name='Holdout close',mode='lines'))
fig.update_layout(title=f'{symbol}: holdout price chart',xaxis_title='New York time',yaxis_title='USD',height=360)
st.plotly_chart(fig,use_container_width=True)
st.subheader('Backtest summary')
a,b,c,d = st.columns(4)
a.metric('Test bars',str(metrics['test_bars']))
b.metric('Target base rate',f'{metrics["base_rate"]:.1%}')
c.metric('Trades',str(metrics['trades']))
d.metric('Win rate after costs',f'{metrics["win_rate"]:.1%}' if metrics['win_rate'] is not None else 'N/A')
a,b,c = st.columns(3)
a.metric('Mean net return/trade',f'{metrics["average_net_return"]:.2%}' if metrics['average_net_return'] is not None else 'N/A')
b.metric('Compounded trade return',f'{metrics["compounded_trade_return"]:.2%}' if metrics['compounded_trade_return'] is not None else 'N/A')
c.metric('Max trade-equity drawdown',f'{metrics["max_drawdown"]:.2%}' if metrics['max_drawdown'] is not None else 'N/A')
st.caption(f'Train bars: {metrics["train_bars"]}. Accuracy: {metrics["accuracy_at_50"]:.1%}. Brier: {metrics["brier"]:.3f}. No broker execution.')
st.subheader('Historical research trades')
st.dataframe(trades,use_container_width=True)
st.download_button('Download trades CSV',trades.to_csv(index=False),file_name=f'{symbol}_trades.csv',mime='text/csv')
