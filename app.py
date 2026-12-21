import streamlit as st
import pandas as pd
import numpy as np
import requests
import plotly.graph_objects as go
from datetime import datetime,timedelta,timezone
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score,roc_auc_score,brier_score_loss,precision_score,recall_score,confusion_matrix

st.set_page_config(page_title='Tesla AI & News Research',layout='wide')
st.title('Tesla (TSLA) AI + News Research Lab')
st.caption('Tesla only. Alpaca IEX 5-minute candles, news headlines, and chronological out-of-sample model evaluation. No orders.')
with st.sidebar:
    horizon=st.selectbox('Forecast horizon',[5,15,30,60],index=2)
    target=st.number_input('Target increase (%)',0.05,5.0,0.30,0.05)/100
    cutoff=st.slider('BUY signal threshold (%)',50,90,60)/100
    st.button('Refresh data')
try:
    key=st.secrets['ALPACA_API_KEY'];secret=st.secrets['ALPACA_SECRET_KEY']
except Exception:
    st.error('Add ALPACA_API_KEY and ALPACA_SECRET_KEY to Streamlit Secrets.')
    st.stop()
headers={'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret}
@st.cache_data(ttl=300,show_spinner=False)
def load_bars(key,secret):
    now=datetime.now(timezone.utc)
    params={'timeframe':'5Min','start':(now-timedelta(days=45)).isoformat(),'end':(now-timedelta(minutes=2)).isoformat(),'feed':'iex','adjustment':'all','limit':10000,'sort':'asc'}
    rows=[]
    for _ in range(15):
        r=requests.get('https://data.alpaca.markets/v2/stocks/TSLA/bars',headers={'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret},params=params,timeout=25)
        r.raise_for_status(); body=r.json();rows.extend(body.get('bars',[]))
        if not body.get('next_page_token'):break
        params['page_token']=body['next_page_token']
    if not rows:raise ValueError('No TSLA bars returned')
    d=pd.DataFrame(rows)
    d.index=pd.DatetimeIndex(pd.to_datetime(d['t'],utc=True)).tz_convert('America/New_York')
    d=d.rename(columns={'o':'open','h':'high','l':'low','c':'close','v':'volume'})[['open','high','low','close','volume']].astype(float)
    return d.sort_index().between_time('09:30','15:55')
@st.cache_data(ttl=900,show_spinner=False)
def load_news(key,secret):
    params={'symbols':'TSLA','limit':50,'sort':'desc','start':(datetime.now(timezone.utc)-timedelta(days=7)).isoformat()}
    r=requests.get('https://data.alpaca.markets/v1beta1/news',headers={'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret},params=params,timeout=20)
    r.raise_for_status()
    return r.json().get('news',[])
POS={'beat','growth','record','profit','upgrade','surge','strong','approval','increase','partnership'}
NEG={'miss','decline','recall','lawsuit','downgrade','fall','weak','investigation','drop','cut'}
def sentiment(title):
    words=set(''.join(ch.lower() if ch.isalpha() else ' ' for ch in title).split())
    return len(words&POS)-len(words&NEG)
try:
    raw=load_bars(key,secret);news=load_news(key,secret)
except Exception as e:
    st.error(f'Data unavailable: {e}');st.stop()
# Headlines are descriptive context only: no historical point-in-time news features are used for model training.
news_score=sum(sentiment(n.get('headline','')) for n in news[:20])
st.info(f'Latest TSLA candle: {raw.index[-1]} · close ${raw.close.iloc[-1]:,.2f} · news headline score (last 20): {news_score:+d}. News score is a simple keyword indicator, not an AI sentiment model.')
d=raw.copy();c=d.close
for n in [1,3,6,12]:d[f'r{n}']=c.pct_change(n)
d['range']=(d.high-d.low)/c
d['volrel']=d.volume/d.volume.rolling(20).mean()
d['ma20']=c/c.rolling(20).mean()-1
d['sigma']=c.pct_change().rolling(20).std()
d['hour']=d.index.hour
steps=horizon//5
same=pd.Series(d.index.date,index=d.index).eq(pd.Series(d.index.date,index=d.index).shift(-steps))
d['future']=(c.shift(-steps)/c-1).where(same)
d['target']=np.where(d.future.notna(),(d.future>=target).astype(float),np.nan)
cols=['r1','r3','r6','r12','range','volrel','ma20','sigma','hour']
trainable=d.replace([np.inf,-np.inf],np.nan).dropna(subset=cols+['target']).copy()
if len(trainable)<500:st.error('Insufficient training history');st.stop()
split=int(len(trainable)*.7)
train=trainable.iloc[:split-steps];test=trainable.iloc[split:].copy()
if train.target.nunique()<2:st.error('Training data has only one class; try a lower target');st.stop()
model=HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=15,l2_regularization=5,random_state=42)
model.fit(train[cols],train.target.astype(int));p=model.predict_proba(test[cols])[:,list(model.classes_).index(1)]
y=test.target.astype(int).to_numpy();pred=(p>=cutoff).astype(int)
tp=int(((pred==1)&(y==1)).sum());fp=int(((pred==1)&(y==0)).sum());tn=int(((pred==0)&(y==0)).sum());fn=int(((pred==0)&(y==1)).sum())
latest=d.replace([np.inf,-np.inf],np.nan).dropna(subset=cols).iloc[[-1]]
latest_p=float(model.predict_proba(latest[cols])[0,list(model.classes_).index(1)])
st.subheader('Latest price-only AI forecast')
a,b,c=st.columns(3)
a.metric('Probability target rise',f'{latest_p:.1%}')
b.metric('Research signal','CANDIDATE' if latest_p>=cutoff else 'NO TRADE')
c.metric('Forecast horizon',f'{horizon} min')
st.warning('News headlines are shown alongside the forecast but do not change the AI probability. Combining historical news with price training requires timestamp-aligned historical headlines to avoid look-ahead bias.')
st.subheader('Accuracy report: unseen chronological test period')
a,b,c,d=st.columns(4)
a.metric('Test predictions',len(y));b.metric('Accuracy',f'{accuracy_score(y,pred):.1%}')
c.metric('ROC AUC',f'{roc_auc_score(y,p):.3f}' if len(set(y))>1 else 'N/A')
d.metric('Brier score',f'{brier_score_loss(y,p):.3f}')
a,b,c,d=st.columns(4)
a.metric('BUY precision',f'{precision_score(y,pred,zero_division=0):.1%}')
b.metric('BUY recall',f'{recall_score(y,pred,zero_division=0):.1%}')
c.metric('Target hit base rate',f'{y.mean():.1%}')
d.metric('Always NO TRADE accuracy',f'{1-y.mean():.1%}')
st.markdown('**Confusion matrix (actual versus predicted)**')
st.dataframe(pd.DataFrame({'Actual target reached':[tp,fn],'Actual target missed':[fp,tn]},index=['Predicted BUY','Predicted NO TRADE']),use_container_width=True)
report=test[['close','future']].copy();report['actual_target']=y;report['probability']=p;report['predicted_buy']=pred;report['correct']=(y==pred)
st.dataframe(report.sort_index(ascending=False).head(250),use_container_width=True)
st.download_button('Download full accuracy report CSV',report.to_csv(),file_name='tsla_accuracy.csv',mime='text/csv')
st.subheader('Recent Tesla news headlines')
if not news:st.write('No headlines returned by Alpaca for the selected period.')
for n in news[:12]:
    headline=n.get('headline','Untitled');url=n.get('url','');stamp=n.get('created_at','')
    if url and url.startswith('https://'):st.markdown(f'- [{headline}]({url}) · {stamp} · keyword score {sentiment(headline):+d}')
    else:st.write(f'- {headline} · {stamp}')
st.caption('Alpaca free IEX data is exchange-limited. Historical candle-close signals are not executable fills. This prototype does not submit orders, and predictive performance is unproven.')
