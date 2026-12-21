import streamlit as st
import pandas as pd
from data_sources import fetch_bars,fetch_news,GROUPS
from engine import prepare,correlations,headline_score
from strategy import experiment
st.set_page_config(page_title='Tesla AI V6 | Honest Profitability Lab',layout='wide')
st.title('Tesla AI V6 | Profitability Research Lab')
st.warning('Research and paper simulation only. Positive returns cannot be guaranteed. The final test is not used to choose the model.')
with st.sidebar:
    horizon=st.selectbox('Forecast horizon (minutes)',[15,30,60],index=1)
    cost=st.number_input('Round-trip costs (bps)',min_value=0.,max_value=200.,value=30.,step=5.)
    capital=st.number_input('Virtual deposit ($)',min_value=100.,value=1000.,step=100.)
    st.caption('Historical IEX bars; no real orders. Market, peers, materials and semiconductor proxies are lagged.')
try:
    key=st.secrets['ALPACA_API_KEY'];secret=st.secrets['ALPACA_SECRET_KEY']
except Exception:
    st.error('Set ALPACA_API_KEY and ALPACA_SECRET_KEY in Streamlit Secrets.');st.stop()
try:
    frames=fetch_bars(key,secret)
    try:articles=fetch_news(key,secret)
    except Exception as e:
        articles=[];st.warning(f'Historical news unavailable: {str(e)[:150]}')
    d,base,factors,newscols,_=prepare(frames,articles,horizon,cost)
    report=experiment(d,base,factors,newscols if articles else [],horizon,cost,capital)
except Exception as e:
    st.error(f'Research could not run: {e}');st.stop()
st.subheader('Untouched chronological holdout (final 20%)')
c1,c2,c3,c4=st.columns(4)
c1.metric('Starting capital',f'${capital:,.2f}')
c2.metric('Final virtual balance',f'${report["ending"]:,.2f}',f'{report["return_pct"]:+.2f}%')
c3.metric('Completed trades',report['count'])
c4.metric('Max drawdown',f'{report["max_drawdown_pct"]:.2f}%')
st.caption('Trades use next available 5-minute close, one position at a time, fixed horizon, no overnight positions, and assumed round-trip cost. This is still optimistic compared with executable quotes.')
st.subheader('Accuracy and model selection')
metrics={'Selected feature group':report['model'],'BUY threshold':f'{report["threshold"]:.0%}',
         'Training rows':report['train_rows'],'Validation rows':report['validation_rows'],
         'Holdout rows':report['n'],'Holdout accuracy':f'{report["accuracy"]:.1%}' if report['accuracy'] is not None else 'N/A',
         'Always-majority baseline':f'{report["baseline"]:.1%}',
         'ROC AUC':round(report['auc'],3) if report['auc'] is not None else 'N/A',
         'Brier score':round(report['brier'],3) if report['brier'] is not None else 'N/A','BUY precision':f'{report["precision"]:.1%}' if report['precision'] is not None else 'N/A',
         'Correct BUY signals':report['tp'],'Incorrect BUY signals':report['fp'],
         'Trade win rate':f'{report["win_rate"]:.1%}' if report['win_rate'] is not None else 'N/A',
         'Validation balance':f'${report["validation_balance"]:,.2f}'}
st.dataframe(pd.DataFrame(metrics.items(),columns=['Metric','Result']),hide_index=True,use_container_width=True)
if report['count']:
    st.subheader('Trade-by-trade account value')
    st.line_chart(report['trades'].set_index('exit_time')['balance'])
    st.dataframe(report['trades'],use_container_width=True)
    st.download_button('Download trades CSV',report['trades'].to_csv(index=False),'tsla_v3_trades.csv','text/csv')
st.subheader('Out-of-sample predictions')
st.dataframe(report['predictions'].tail(100),use_container_width=True)
st.download_button('Download predictions CSV',report['predictions'].to_csv(index=False),'tsla_v3_predictions.csv','text/csv')
st.subheader('Market and supplier-sector relationships')
corr=correlations(frames)
if not corr.empty:st.dataframe(corr,use_container_width=True)
st.caption('Proxies are not a verified comprehensive supplier list. Panasonic and CATL are not included in the US IEX intraday feed. Historical news uses timestamp-buffered keyword sentiment, not FinBERT. The model cannot establish causality.')
st.subheader('Recent Tesla news')
for a in sorted(articles,key=lambda x:x.get('created_at',''),reverse=True)[:10]:
    st.write(f"{a.get('created_at','')} | {a.get('headline','')} | score {headline_score(a.get('headline','')):+d}")
