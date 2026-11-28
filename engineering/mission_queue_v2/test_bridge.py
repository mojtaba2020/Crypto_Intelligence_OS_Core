import unittest
from recovery import RecoveryQueue
from bridge import accept, mission_spec, mission_key, BOT

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.q = RecoveryQueue(':memory:', lambda: 1000)
        self.q.attest(0,100,'synthetic')
        self.spec = mission_spec('owner/repo',117,'a'*40,10)
        self.key = mission_key(self.spec)
        self.q.reserve(self.key,self.spec,'agent')
        self.r = dict(login=BOT,repo='owner/repo',pr=117,head='a'*40,request_id=10,id=11,state='done')
    def tearDown(self): self.q.db.close()
    def test_valid(self):
        accept(self.q,self.spec,'agent',self.r)
        self.assertEqual(self.q.latest(self.key),('done','agent'))
    def test_wrong_identity(self):
        for k,v in [('login','other'),('pr',126),('head','b'*40),('repo','other/repo')]:
            with self.assertRaises(ValueError): accept(self.q,self.spec,'agent',dict(self.r,**{k:v}))
        self.assertEqual(self.q.latest(self.key),('reserved','agent'))
    def test_missing_request(self):
        del self.r['request_id']
        with self.assertRaises(ValueError): accept(self.q,self.spec,'agent',self.r)
    def test_duplicate(self):
        accept(self.q,self.spec,'agent',self.r)
        with self.assertRaises(ValueError): accept(self.q,self.spec,'agent',self.r)
        self.assertFalse(self.q.reserve(self.key,self.spec,'agent'))
