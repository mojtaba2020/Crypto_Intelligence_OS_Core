import json, hashlib, sys, struct
from pathlib import Path
from fractions import Fraction
from datetime import datetime, timezone

def require(ok, msg):
    if not ok: raise ValueError(msg)

def block(b):
    tx=b['tx']; require(len(tx)==b['n_tx'],'transaction count')
    require(b['main_chain'],'not main chain')
    require(tx[0]['inputs'][0]['prev_out']['n']==4294967295,'coinbase')
    bits=b['bits']; target=(bits & 0x7fffff) << (8*((bits>>24)-3))
    header=struct.pack('<I',b['ver'])+bytes.fromhex(b['prev_block'])[::-1]+bytes.fromhex(b['mrkl_root'])[::-1]+struct.pack('<III',b['time'],bits,b['nonce'])
    h=hashlib.sha256(hashlib.sha256(header).digest()).digest()[::-1].hex()
    require(h==b['hash'] and int(h,16)<=target,'header proof')
    ins=set(); outs=set(); cb=set(); fees=0; missing=0
    for i,t in enumerate(tx):
        require(len(t['inputs'])==t['vin_sz'] and len(t['out'])==t['vout_sz'],'transaction shape')
        for o in t['out']:
            if o.get('addr'): (cb if i==0 else outs).add(o['addr'])
            else: missing+=1
        if i:
            prev=[v['prev_out'] for v in t['inputs']]
            fee=sum(v['value'] for v in prev)-sum(o['value'] for o in t['out'])
            require(fee>=0 and fee==t['fee'],'fee mismatch'); fees+=fee
            for v in prev:
                if v.get('addr'): ins.add(v['addr'])
                else: missing+=1
    require(fees==b['fee'],'block fee mismatch')
    issued=sum(o['value'] for o in tx[0]['out'])-fees
    subsidy=5_000_000_000 >> (b['height']//210000)
    require(issued<=subsidy,'excess subsidy')
    return dict(height=b['height'],day=datetime.fromtimestamp(b['time'],timezone.utc).date().isoformat(),issued_sat=issued,fees_sat=fees,work=(1<<256)//(target+1),inputs=ins,outputs=outs,coinbase=cb,unmapped=missing)

def aggregate(rows):
    require(bool(rows),'empty sample'); require(len({r['height'] for r in rows})==len(rows),'duplicate heights')
    require(len({r['day'] for r in rows})==1,'mixed days')
    a,b,c=(set().union(*(r[k] for r in rows)) for k in ('inputs','outputs','coinbase'))
    return dict(blocks=len(rows),issued_sat=sum(r['issued_sat'] for r in rows),work=sum(r['work'] for r in rows),input_addresses=len(a),output_addresses=len(b),shared=len(a&b),coinbase_addresses=len(c),active_excluding_coinbase=len(a|b),active_including_coinbase=len(a|b|c),unmapped=sum(r['unmapped'] for r in rows),complete_day=False,train_eligible=False)

if __name__=='__main__':
    rows=[]
    for p in map(Path,sys.argv[1:]):
        raw=p.read_bytes(); r=block(json.loads(raw)); rows.append(r)
        print(json.dumps(dict(sha256=hashlib.sha256(raw).hexdigest(),height=r['height'],**aggregate([r]))))
    print(json.dumps(aggregate(rows)))
