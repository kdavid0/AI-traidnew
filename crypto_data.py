"""Alpaca historical BTC/USD five-minute bars; research use only."""
from datetime import datetime, timedelta, timezone
import pandas as pd
import requests


def get_crypto_bars(symbol='BTC/USD', days=45):
    if symbol != 'BTC/USD':
        raise ValueError('Only BTC/USD is supported')
    end = datetime.now(timezone.utc) - timedelta(minutes=6)
    start = end - timedelta(days=days)
    params = {'symbols':symbol,'timeframe':'5Min','start':start.isoformat(),
              'end':end.isoformat(),'limit':10000,'sort':'asc'}
    rows=[]
    with requests.Session() as session:
        for _ in range(30):
            response=session.get('https://data.alpaca.markets/v1beta3/crypto/us/bars',params=params,timeout=30)
            if not response.ok:
                raise ValueError(f'Alpaca crypto HTTP {response.status_code}: {response.text[:160]}')
            payload=response.json()
            rows.extend(payload.get('bars',{}).get(symbol,[]))
            token=payload.get('next_page_token')
            if not token:
                break
            params['page_token']=token
        else:
            raise ValueError('Crypto data exceeded 30 pages; shorten history')
    if not rows:
        raise ValueError('No Bitcoin price bars returned')
    d=pd.DataFrame(rows)
    d.index=pd.DatetimeIndex(pd.to_datetime(d['t'],utc=True)).tz_convert('America/New_York')
    d=d.rename(columns={'o':'open','h':'high','l':'low','c':'close','v':'volume'})
    return d[['open','high','low','close','volume']].astype(float).sort_index().loc[lambda x: ~x.index.duplicated(keep='last')]
