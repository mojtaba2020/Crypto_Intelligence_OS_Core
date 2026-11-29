"""Quarantined historical collector. No automatic execution or training export."""
import json, sqlite3, hashlib, base64, urllib.request
from decimal import Decimal
from datetime import datetime, timezone
from onchain_reconstruct import require, aggregate

def sat(x):
    n=Decimal(str(x))*100000000
    require(n==int(n),'fractional satoshi')
    return int(n)

def rpc_row(b):
    require(b['confirmations']>0 and len(b['tx'])==b['nTx'],'chain or count')
    a,o,c=set(),set(),set(); fees=missing=0
    def address(s, dest):
        nonlocal missing
        if s.get('address'): dest.add(s['address'])
        else: missing+=1
    for i,t in enumerate(b['tx']):
        require(('coinbase' in t['vin'][0])==(i==0),'coinbase order')
        for v in t['vout']: address(v['scriptPubKey'],c if i==0 else o)
        if i:
            f=sum(sat(v['prevout']['value']) for v in t['vin'])-sum(sat(v['value']) for v in t['vout'])
            require(f>=0 and f==sat(t['fee']),'fee'); fees+=f
            for v in t['vin']: address(v['prevout']['scriptPubKey'],a)
    issued=sum(sat(v['value']) for v in b['tx'][0]['vout'])-fees
    require(issued<=5000000000>>(b['height']//210000),'subsidy')
    bits=int(b['bits'],16); exp=bits>>24; mant=bits&0x7fffff
    target=mant<<(8*(exp-3)) if exp>=3 else mant>>(8*(3-exp))
    require(not bits&0x800000 and 0<target<2**256,'target')
    return dict(height=b['height'],day=datetime.fromtimestamp(b['time'],timezone.utc).date().isoformat(),issued_sat=issued,work=2**256//(target+1),inputs=a,outputs=o,coinbase=c,unmapped=missing)

class RPC:
    def __init__(self,cookie):
        self.auth=base64.b64encode(cookie.strip().encode()).decode()
    def __call__(self,method,*params):
        req=urllib.request.Request('http://127.0.0.1:8332',json.dumps(dict(jsonrpc='1.0',id='research',method=method,params=params)).encode(),{'Authorization':'Basic '+self.auth,'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=60) as f: r=json.load(f,parse_float=Decimal)
        require(not r['error'],'RPC error'); return r['result']

def collect(rpc,db,start,end,batch=32):
    require(0<start<=end and 1<=batch<=128,'bounds')
    db.execute('CREATE TABLE IF NOT EXISTS blocks(height INTEGER PRIMARY KEY, hash TEXT UNIQUE, raw TEXT, fetched TEXT)')
    for h in range(start,end+1):
        bh=rpc('getblockhash',h)
        old=db.execute('SELECT hash FROM blocks WHERE height=?',(h,)).fetchone()
        if old:
            require(old[0]==bh,'reorg: stop'); continue
        b=rpc('getblock',bh,3); require(b['hash']==bh and b['height']==h,'identity'); rpc_row(b)
        require(rpc('getblockhash',h)==bh,'reorg: stop')
        raw=json.dumps(b,default=str,sort_keys=True)
        db.execute('INSERT INTO blocks VALUES(?,?,?,?)',(h,bh,raw,datetime.now(timezone.utc).isoformat()))
        if (h-start+1)%batch==0: db.commit()
    db.commit()

def report(db,day):
    rows=[]; heights=[]; digests=[]
    for h,bh,raw,fetched in db.execute('SELECT * FROM blocks ORDER BY height'):
        b=json.loads(raw); r=rpc_row(b)
        if r['day']==day:
            rows.append(r); heights.append(h); digests.append(hashlib.sha256(raw.encode()).hexdigest())
    out=aggregate(rows)
    # Header timestamps are nonmonotonic: contiguous heights alone cannot certify a full UTC day.
    out.update(day=day,contiguous_sample=heights==list(range(min(heights),max(heights)+1)),complete_day=False,train_eligible=False,first_seen_at_utc=None,canonical_json_sha256=digests)
    return out
