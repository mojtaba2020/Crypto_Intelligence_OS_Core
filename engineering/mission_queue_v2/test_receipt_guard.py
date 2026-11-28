import unittest
from receipt_guard import verify,BOT,BOT_ID
class Tests(unittest.TestCase):
    def setUp(self):
        self.head='a'*40
        self.prefix='https://github.com/o/r/pull/1#issuecomment-'
        self.r=dict(id=1,url=self.prefix+'1')
        self.c=dict(id=2,url=self.prefix+'2',user=dict(id=BOT_ID,login=BOT),in_reply_to_id=1,body=self.head+' https://chatgpt.com/s/cd_abcd')
    def check(self): return verify(self.c,self.r,'o/r',1,self.head)
    def test_valid(self): self.assertEqual(self.check()['task_id'],'cd_abcd')
    def test_unlinked(self):
        self.c['in_reply_to_id']=None
        with self.assertRaises(ValueError): self.check()
    def test_spoof(self):
        self.c['user']['id']=1
        with self.assertRaises(ValueError): self.check()
    def test_scope(self):
        self.c['url']='https://github.com/o/r/pull/2#issuecomment-2'
        with self.assertRaises(ValueError): self.check()
    def test_ambiguous(self):
        self.c['body']+=' https://chatgpt.com/s/cd_eeee'
        with self.assertRaises(ValueError): self.check()
