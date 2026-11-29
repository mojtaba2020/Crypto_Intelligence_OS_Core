import unittest, sqlite3, json
from pathlib import Path
from onchain_rpc import collect, report, rpc_row
from onchain_reconstruct import block, aggregate

def fixture(h):
    return dict(height=h,hash=f'{h:064x}',confirmations=10,nTx=1,time=1388621481,bits='1903a30c',tx=[dict(vin=[dict(coinbase='00')],vout=[dict(value=25,scriptPubKey=dict(address='a'))])])
class Fake:
    def __init__(self): self.fail=None; self.changed=None
    def __call__(self,m,*p):
        if m=='getblockhash': return 'f'*64 if p[0]==self.changed else fixture(p[0])['hash']
        h=int(p[0],16)
        if h==self.fail: raise ConnectionError('offline')
        return fixture(h)
class Tests(unittest.TestCase):
    def setUp(self): self.db=sqlite3.connect(':memory:'); self.rpc=Fake()
    def tearDown(self): self.db.close()
    def test_resume(self):
        self.rpc.fail=3
        with self.assertRaises(ConnectionError): collect(self.rpc,self.db,1,4,2)
        self.assertEqual(self.db.execute('select count(*) from blocks').fetchone()[0],2)
        self.rpc.fail=None; collect(self.rpc,self.db,1,4,2)
        self.assertEqual(self.db.execute('select count(*) from blocks').fetchone()[0],4)
    def test_duplicate(self):
        collect(self.rpc,self.db,1,2); collect(self.rpc,self.db,1,2)
        self.assertEqual(self.db.execute('select count(*) from blocks').fetchone()[0],2)
    def test_reorg(self):
        collect(self.rpc,self.db,1,2); self.rpc.changed=1
        with self.assertRaisesRegex(ValueError,'reorg'): collect(self.rpc,self.db,1,2)
    def test_partial_day(self):
        collect(self.rpc,self.db,1,2); r=report(self.db,'2014-01-02')
        self.assertFalse(r['complete_day']); self.assertFalse(r['train_eligible']); self.assertIsNone(r['first_seen_at_utc'])
    def test_gap(self):
        collect(self.rpc,self.db,1,1); collect(self.rpc,self.db,3,3)
        self.assertFalse(report(self.db,'2014-01-02')['contiguous_sample'])
    def test_real(self):
        paths=list(Path(__file__).parent.glob('000000*.json'))
        if len(paths)!=2: self.skipTest('owner fixtures not distributed')
        r=aggregate([block(json.loads(p.read_bytes())) for p in paths]); self.assertEqual(r['issued_sat'],5000000000); self.assertEqual(r['active_including_coinbase'],1971)
if __name__=='__main__': unittest.main()
