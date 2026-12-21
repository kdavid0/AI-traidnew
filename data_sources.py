from datetime import datetime,timedelta,timezone
import pandas as pd
import requests
import streamlit as st

# US-listed proxies; overseas supplier securities cannot be inferred from US proxies.
GROUPS={'Market': ['QQQ','SPY','XLY'], 'EV peers':['RIVN','LCID','GM','F'],
        'Battery/materials proxies':['ALB','LIT'], 'Semiconductor proxies':['NVDA','ON','STM','SWKS']}
SYMBOLS=['TSLA']+sum(GROUPS.values(),[])
BASE='https://data.alpaca.markets'

def headers(key,secret):return {'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret}

@st.cache_data(ttl=300,show_spinner=False)
def fetch_bars(key,secret,days=180):
    end=datetime.now(timezone.utc)-timedelta(minutes=3)
    start=end-timedelta(days=days)
    params={'symbols':','.join(SYMBOLS),'timeframe':'5Min','start':start.isoformat(),
            'end':end.isoformat(),'feed':'iex','adjustment':'all','limit':10000,'sort':'asc'}
    allbars={}; seen=set()
    with requests.Session() as session:
        for _ in range(100):
            r=session.get(BASE+'/v2/stocks/bars',params=params,headers=headers(key,secret),timeout=30)
            r.raise_for_status(); body=r.json()
            for sym,records in body.get('bars',{}).items():allbars.setdefault(sym,[]).extend(records)
            token=body.get('next_page_token')
            if not token:break
            if token in seen:raise RuntimeError('Repeated pagination token')
            seen.add(token);params['page_token']=token
        else:raise RuntimeError('Market history exceeds page limit; shorten lookback')
    frames={}
    for sym,records in allbars.items():
        if not records:continue
        d=pd.DataFrame(records)
        d.index=pd.DatetimeIndex(pd.to_datetime(d['t'],utc=True)).tz_convert('America/New_York')
        d=d.rename(columns={'o':'open','h':'high','l':'low','c':'close','v':'volume'})
        frames[sym]=d[['open','high','low','close','volume']].astype(float).sort_index().loc[lambda x:~x.index.duplicated()].between_time('09:30','15:55')
    if 'TSLA' not in frames or len(frames['TSLA'])<500:raise RuntimeError('Insufficient Tesla price data')
    return frames

@st.cache_data(ttl=900,show_spinner=False)
def fetch_news(key,secret,days=180,max_pages=100):
    now=datetime.now(timezone.utc)
    params={'symbols':'TSLA','start':(now-timedelta(days=days)).isoformat(),
            'end':now.isoformat(),'limit':50,'sort':'asc'}
    articles=[];seen=set()
    with requests.Session() as session:
        for _ in range(max_pages):
            r=session.get(BASE+'/v1beta1/news',params=params,headers=headers(key,secret),timeout=25)
            r.raise_for_status();body=r.json();articles.extend(body.get('news',[]))
            token=body.get('next_page_token')
            if not token:break
            if token in seen:break
            seen.add(token);params['page_token']=token
    return articles
