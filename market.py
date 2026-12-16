from datetime import datetime,timedelta,timezone
import pandas as pd
import requests
import streamlit as st

BASE='https://data.alpaca.markets/v1beta3/crypto/us'

def headers(key,secret):
    return {'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret}

@st.cache_data(ttl=55,show_spinner=False)
def minute_bars(key,secret,days=5):
    now=datetime.now(timezone.utc)
    end=now.replace(second=0,microsecond=0)-timedelta(minutes=1)
    start=end-timedelta(days=days)
    params={'symbols':'BTC/USD','timeframe':'1Min','start':start.isoformat(),
            'end':end.isoformat(),'limit':10000,'sort':'asc'}
    rows=[]
    with requests.Session() as session:
        for _ in range(15):
            r=session.get(BASE+'/bars',headers=headers(key,secret),params=params,timeout=25)
            r.raise_for_status()
            payload=r.json(); rows.extend(payload.get('bars',{}).get('BTC/USD',[]))
            token=payload.get('next_page_token')
            if not token: break
            params['page_token']=token
        else: raise ValueError('Too many bar pages')
    if not rows: raise ValueError('No Bitcoin candles returned')
    d=pd.DataFrame(rows)
    d.index=pd.DatetimeIndex(pd.to_datetime(d['t'],utc=True))
    d=d.rename(columns={'o':'open','h':'high','l':'low','c':'close','v':'volume'})
    return d[['open','high','low','close','volume']].astype(float).sort_index().loc[lambda x:~x.index.duplicated()]

@st.cache_data(ttl=4,show_spinner=False)
def latest_quote(key,secret):
    r=requests.get(BASE+'/latest/quotes',headers=headers(key,secret),params={'symbols':'BTC/USD'},timeout=12)
    r.raise_for_status()
    q=r.json().get('quotes',{}).get('BTC/USD')
    if not q: raise ValueError('No BTC quote returned')
    bid=float(q['bp']); ask=float(q['ap'])
    stamp=pd.Timestamp(q['t']).tz_convert('UTC')
    if not (0<bid<=ask): raise ValueError('Invalid quote')
    age=(pd.Timestamp.now(tz='UTC')-stamp).total_seconds()
    if age>60 or age< -5: raise ValueError(f'Quote is stale or clock differs ({age:.0f}s)')
    return {'bid':bid,'ask':ask,'time':stamp.isoformat(),'age':age}
