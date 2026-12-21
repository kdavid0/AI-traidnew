import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from data_sources import fetch_bars,fetch_news,GROUPS
from engine import prepare,evaluate,summary,correlations,headline_score

st.set_page_config(page_title='Tesla Multi-Factor AI Research',layout='wide')
st.title('Tesla Multi-Factor AI | Market + Supply Chain + News')
st.caption('TSLA only · Alpaca market data · historical timestamp-aligned headlines · expanding-window validation · research, not trading')
with st.sidebar:
    horizon=st.selectbox('Forecast horizon (minutes)',[5,15,30,60],index=2)
    cost=st.number_input('Required gain / estimated round-trip cost (bps)',5.,200.,30.,5.)
    cutoff=st.slider('BUY probability threshold (%)',50,90,60)/100
    st.caption('30 bps = 0.30%. This is an assumed target, not a measured TSLA execution cost.')
    st.button('Refresh data')
try:
    key=st.secrets['ALPACA_API_KEY'];secret=st.secrets['ALPACA_SECRET_KEY']
except Exception:
    st.error('Add ALPACA_API_KEY and ALPACA_SECRET_KEY in this Streamlit app’s Secrets settings.');st.stop()
try:
    with st.spinner('Loading TSLA, market proxies, supplier-related proxies and timestamped Tesla news...'):
        frames=fetch_bars(key,secret)
        try:
            articles=fetch_news(key,secret)
            news_status=f'{len(articles)} historical articles retrieved'
        except Exception as ex:
            articles=[];news_status=f'News unavailable ({str(ex)[:120]}). News model disabled.'
        data,base,factors,newscols,threshold=prepare(frames,articles,horizon,cost)
        models={'Tesla price only':base}
        if factors:models['Tesla + market/industry factors']=base+factors
        if articles:models['Tesla + factors + historical news']=base+factors+newscols
        results={name:evaluate(data,features,horizon) for name,features in models.items()}
except Exception as e:
    st.error(f'Unable to run research: {e}');st.stop()

st.info(f'Latest TSLA IEX close: **${frames["TSLA"].close.iloc[-1]:,.2f}** · bar: **{frames["TSLA"].index[-1]}** · {news_status}')
st.warning('The factors are candidate relationships, not proof of causation or confirmed active suppliers. Historical news scoring is a simple keyword signal. The model uses an IEX-only feed and is not validated for live execution.')
rows=[]
for name,res in results.items():
    m=summary(res,cutoff)
    rows.append({'Model':name,'Test rows':m['n'],'Accuracy':m['accuracy'],'Baseline accuracy':m['baseline'],
                 'ROC AUC':m['auc'],'Brier':m['brier'],'BUY precision':m['precision'],
                 'BUY recall':m['recall'],'Target hit rate':m['event_rate'],'TP':m['tp'],'FP':m['fp'],'TN':m['tn'],'FN':m['fn']})
comparison=pd.DataFrame(rows)
st.subheader('Model comparison: same historical walk-forward method')
st.dataframe(comparison.style.format({'Accuracy':'{:.1%}','Baseline accuracy':'{:.1%}','ROC AUC':'{:.3f}',
    'Brier':'{:.3f}','BUY precision':'{:.1%}','BUY recall':'{:.1%}','Target hit rate':'{:.1%}'},na_rep='N/A'),use_container_width=True)
st.caption('AUC > 0.5 and accuracy above baseline are minimum checks, not evidence of profitability. Higher forecast horizons have overlapping outcomes. No model is declared a winner automatically.')
chosen=st.selectbox('Inspect model',list(results),index=len(results)-1)
res=results[chosen];m=summary(res,cutoff)
st.subheader('Detailed accuracy report')
a,b,c,d=st.columns(4)
a.metric('Correct BUY',m['tp']);b.metric('False BUY',m['fp']);c.metric('Missed increases',m['fn']);d.metric('Correct NO TRADE',m['tn'])
fig=go.Figure(go.Scatter(x=res.index,y=res.probability,mode='lines',name='Probability of gain above costs'))
fig.update_layout(height=320,title='Walk-forward probability history',yaxis_title='Probability',xaxis_title='New York time')
st.plotly_chart(fig,use_container_width=True)
view=res[['close','future_return','target','probability','fold']].copy()
view['predicted_buy']=view.probability>=cutoff
view['correct']=view.predicted_buy==view.target.astype(bool)
st.dataframe(view.sort_index(ascending=False).head(200),use_container_width=True)
st.download_button('Download all prediction results',view.to_csv(),file_name='tsla_multifactor_accuracy.csv',mime='text/csv')

st.subheader('Which market and supplier-related stocks move with Tesla?')
corr=correlations(frames)
if not corr.empty:
    st.dataframe(corr.sort_values('Same-bar correlation',ascending=False).style.format({'Same-bar correlation':'{:.3f}'}),use_container_width=True)
st.caption('These are same-bar correlations, descriptive only. Model inputs use prior-bar returns to avoid using simultaneous future-unavailable prices.')
st.markdown('''**Relationships tracked**
- **Broad market:** QQQ (Nasdaq-100), SPY (S&P 500), XLY (consumer discretionary).
- **EV/auto peers:** RIVN, LCID, GM, F.
- **Battery/materials exposure:** ALB and LIT are *industry proxies*, not direct confirmed Tesla suppliers.
- **Semiconductor exposure:** NVDA and ON are *industry proxies*; STM and SWKS have reported Tesla customer relationships, but a price move is not necessarily caused by Tesla.
- **Overseas cell suppliers:** Panasonic (6752.T) and CATL (300750.SZ) are named Tesla suppliers, but are **not directly included** in the intraday model because the free US IEX feed does not cover their home-market listings. Their prices would need a licensed international data feed and careful timezone alignment.
''')
st.subheader('Timestamped Tesla news')
if not articles:st.write('No historical headlines available. Price/factor comparisons still run.')
for a in sorted(articles,key=lambda x:x.get('created_at',''),reverse=True)[:12]:
    title=a.get('headline','Untitled');url=a.get('url','');when=a.get('created_at','')
    if isinstance(url,str) and url.startswith('https://'):
        st.markdown(f'- [{title}]({url}) · {when} · keyword score {headline_score(title):+d}')
    else:st.write(f'- {title} · {when}')
st.caption('News is assigned to candles only after its timestamp plus a 5-minute buffer. Keyword scoring is crude and cannot infer sarcasm, materiality or whether news was already priced in. No broker orders.')
