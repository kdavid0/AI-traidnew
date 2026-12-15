from datetime import datetime, timedelta, timezone
import pandas as pd
import requests

def get_bars(symbol, key, secret, feed='iex', days=45):
    if feed not in ('iex', 'sip'):
        raise ValueError('Unsupported Alpaca feed')
    if not key or not secret:
        raise ValueError('Missing Alpaca credentials in Streamlit Secrets')
    # IEX has recent data on basic plans; SIP may need paid access for the newest bars.
    end = datetime.now(timezone.utc) - timedelta(minutes=16 if feed=='sip' else 1)
    start = end - timedelta(days=days)
    params = {'timeframe':'5Min','start':start.isoformat(),'end':end.isoformat(),
              'feed':feed,'adjustment':'all','limit':10000,'sort':'asc'}
    headers = {'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret}
    rows = []
    with requests.Session() as session:
        for _ in range(20):
            response = session.get(f'https://data.alpaca.markets/v2/stocks/{symbol}/bars',
                                   headers=headers,params=params,timeout=25)
            if not response.ok:
                raise ValueError(f'Alpaca HTTP {response.status_code}: {response.text[:160]}')
            payload = response.json()
            rows.extend(payload.get('bars', []))
            token = payload.get('next_page_token')
            if not token:
                break
            params['page_token'] = token
        else:
            raise ValueError('Too many data pages; shorten date range')
    if not rows:
        raise ValueError('No Alpaca bars returned for selected feed and symbol')
    d = pd.DataFrame(rows)
    d.index = pd.DatetimeIndex(pd.to_datetime(d['t'],utc=True)).tz_convert('America/New_York')
    d = d.rename(columns={'o':'open','h':'high','l':'low','c':'close','v':'volume'})
    d = d[['open','high','low','close','volume']].astype(float)
    return d[~d.index.duplicated(keep='last')].sort_index().between_time('09:30','15:55')
