import requests
import pandas as pd
from datetime import datetime,timedelta,timezone
BASE='https://data.alpaca.markets'
def headers(key,secret):return {'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret}
def bars(key,secret,days=12):
    now=datetime.now(timezone.utc)
    params={'timeframe':'5Min','start':(now-timedelta(days=days)).isoformat(),'end':(now-timedelta(minutes=6)).isoformat(),'feed':'iex','adjustment':'all','limit':10000,'sort':'asc'}
    r=requests.get(BASE+'/v2/stocks/TSLA/bars',params=params,headers=headers(key,secret),timeout=15)
    r.raise_for_status(); records=r.json().get('bars',[])
    if not records:raise ValueError('No TSLA bars available')
    d=pd.DataFrame(records);d.index=pd.to_datetime(d.t,utc=True)
    d=d.rename(columns={'o':'open','h':'high','l':'low','c':'close','v':'volume'})
    return regular_hours(d[['open','high','low','close','volume']].astype(float).sort_index())
def regular_hours(d):
    return d.tz_convert('America/New_York').between_time('09:30','15:55').tz_convert('UTC')
def last_trade(key,secret):
    r=requests.get(BASE+'/v2/stocks/TSLA/trades/latest',params={'feed':'iex'},headers=headers(key,secret),timeout=10)
    r.raise_for_status();t=r.json()['trade']
    return float(t['p']),pd.Timestamp(t['t']).tz_convert('UTC')
