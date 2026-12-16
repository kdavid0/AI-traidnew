"""Local SQLite prediction ledger. Streamlit Community Cloud local storage is ephemeral."""
import sqlite3
from pathlib import Path
import pandas as pd

DB=Path('/tmp/bitcoin_prediction_tracker.sqlite3')

def connect():
    c=sqlite3.connect(str(DB),timeout=10)
    c.execute('''CREATE TABLE IF NOT EXISTS predictions (
        bar_time TEXT NOT NULL, horizon INTEGER NOT NULL, target REAL NOT NULL,
        probability REAL NOT NULL, entry_price REAL NOT NULL, due_time TEXT NOT NULL,
        actual_price REAL, actual_return REAL, outcome INTEGER,
        PRIMARY KEY(bar_time,horizon,target))''')
    c.commit()
    return c

def record(bar_time,horizon,target,probability,entry_price):
    t=pd.Timestamp(bar_time).tz_convert('UTC')
    due=t+pd.Timedelta(minutes=horizon)
    with connect() as c:
        c.execute('''INSERT OR IGNORE INTO predictions
          (bar_time,horizon,target,probability,entry_price,due_time)
          VALUES (?,?,?,?,?,?)''',
          (t.isoformat(),int(horizon),float(target),float(probability),float(entry_price),due.isoformat()))

def settle(prices):
    # Only exact timestamp matches: do not substitute an unrelated candle.
    with connect() as c:
        pending=c.execute('SELECT bar_time,horizon,target,entry_price,due_time FROM predictions WHERE outcome IS NULL').fetchall()
        for bt,h,tgt,entry,due in pending:
            ts=pd.Timestamp(due)
            if ts not in prices.index: continue
            actual=float(prices.loc[ts]); change=actual/entry-1
            c.execute('''UPDATE predictions SET actual_price=?,actual_return=?,outcome=?
                WHERE bar_time=? AND horizon=? AND target=?''',
                (actual,change,int(change>=tgt),bt,h,tgt))

def report():
    with connect() as c:
        return pd.read_sql_query('SELECT * FROM predictions ORDER BY bar_time DESC',c)
