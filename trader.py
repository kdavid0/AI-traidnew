import sqlite3
import pandas as pd

def connect(path):
 db=sqlite3.connect(path,timeout=10)
 db.execute('CREATE TABLE IF NOT EXISTS events (slot TEXT PRIMARY KEY, signal_time TEXT, forecast REAL, action TEXT, price REAL, note TEXT)')
 db.execute('CREATE TABLE IF NOT EXISTS trades (id INTEGER PRIMARY KEY AUTOINCREMENT, entry_time TEXT, entry_price REAL, exit_time TEXT, exit_price REAL, allocation REAL, pnl REAL)')
 db.execute('CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT)')
 db.execute('CREATE TABLE IF NOT EXISTS quotes (time TEXT PRIMARY KEY, price REAL)')
 db.execute('CREATE TABLE IF NOT EXISTS predictions (slot TEXT PRIMARY KEY, time TEXT, price REAL, predicted REAL, target_time TEXT, actual REAL, evaluated_time TEXT)')
 db.execute("INSERT OR IGNORE INTO state VALUES ('balance','1000')")
 db.commit();return db

def balance(db):return float(db.execute("SELECT value FROM state WHERE key='balance'").fetchone()[0])
def position(db):return db.execute('SELECT id,entry_time,entry_price,allocation FROM trades WHERE exit_time IS NULL ORDER BY id DESC LIMIT 1').fetchone()
def record_quote(db,quote_time,price):
 with db:db.execute('INSERT OR IGNORE INTO quotes VALUES (?,?)',(quote_time.isoformat(),price))

def evaluate(db,now):
 pending=db.execute('SELECT slot,price,target_time FROM predictions WHERE actual IS NULL AND target_time<=?',(now.isoformat(),)).fetchall()
 with db:
  for slot,entry,target in pending:
   # First observed quote at/after target, not retroactive interpolation.
   q=db.execute('SELECT time,price FROM quotes WHERE time>=? ORDER BY time LIMIT 1',(target,)).fetchone()
   if q and (pd.Timestamp(q[0])-pd.Timestamp(target)).total_seconds()<=90:
    db.execute('UPDATE predictions SET actual=?,evaluated_time=? WHERE slot=?',(q[1]/entry-1,q[0],slot))

def close_position(db,now,price,cost_bps):
 pos=position(db)
 if not pos:return None
 id_,entered,entry,allocated=pos
 pnl=allocated*(price/entry-1-cost_bps/10000)
 with db:
  db.execute('UPDATE trades SET exit_time=?,exit_price=?,pnl=? WHERE id=?',(now.isoformat(),price,pnl,id_))
  db.execute("UPDATE state SET value=? WHERE key='balance'",(str(balance(db)+pnl),))
 return pnl

def decide(db,now,price,predicted,edge=.003,cost_bps=30,allocation=.25):
 ny=now.tz_convert('America/New_York');slot=ny.floor('10min').isoformat()
 if db.execute('SELECT 1 FROM predictions WHERE slot=?',(slot,)).fetchone():return 'Already evaluated'
 target=now+pd.Timedelta(minutes=10)
 market_entry=ny.weekday()<5 and (ny.hour>9 or (ny.hour==9 and ny.minute>=40)) and (ny.hour<15 or (ny.hour==15 and ny.minute<=40))
 pos=position(db);action='HOLD';note='Forecast below entry threshold'
 if pos:
  held=(now-pd.Timestamp(pos[1])).total_seconds()/60
  # Model-directed exit: bearish forecast, or stop-loss, or max hold.
  net_unreal=price/pos[2]-1-cost_bps/10000
  if held>=5 and (predicted<0 or net_unreal<=-.01 or held>=30 or ny.hour==15 and ny.minute>=50):
   close_position(db,now,price,cost_bps);action='SELL';note='Model exit / risk or time limit'
  else:note='Holding existing position'
 elif market_entry and predicted>cost_bps/10000+edge:
  action='BUY';note='Positive expected return exceeds cost and margin'
 elif not market_entry:note='Outside entry window'
 with db:
  db.execute('INSERT INTO predictions VALUES (?,?,?,?,?,?,?)',(slot,now.isoformat(),price,predicted,target.isoformat(),None,None))
  db.execute('INSERT INTO events VALUES (?,?,?,?,?,?)',(slot,now.isoformat(),predicted,action,price,note))
  if action=='BUY':db.execute('INSERT INTO trades (entry_time,entry_price,allocation) VALUES (?,?,?)',(now.isoformat(),price,balance(db)*allocation))
 return action
