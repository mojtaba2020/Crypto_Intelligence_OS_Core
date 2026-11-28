import tempfile
import unittest
from pathlib import Path
from mission_queue import Queue

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'q.db'
        self.q = Queue(self.path)
        self.q.enqueue('a','offline audit')
    def tearDown(self):
        self.q.db.close()
        self.tmp.cleanup()
    def test_unknown(self):
        self.assertIsNone(self.q.claim('x'))
    def test_quota(self):
        self.q.gate(0,0,True)
        self.assertIsNone(self.q.claim('x'))
    def test_cap(self):
        self.q.gate(1000,100,True)
        self.assertIsNone(self.q.claim('x'))
    def test_unverified(self):
        self.q.gate(0,100)
        self.assertIsNone(self.q.claim('x'))
    def test_duplicate(self):
        self.q.enqueue('a','offline audit')
        with self.assertRaises(ValueError): self.q.enqueue('a','other')
        self.q.gate(0,100,True)
        self.assertEqual(self.q.claim('x')[0],'a')
        other=Queue(self.path)
        try: self.assertIsNone(other.claim('y'))
        finally: other.db.close()
    def test_resume(self):
        self.q.gate(0,100,True)
        self.q.claim('x')
        self.q.finish('a',1,'x','paused','checkpoint-1')
        self.q.resume('a')
        self.q.db.close()
        self.q=Queue(self.path)
        self.assertEqual(self.q.claim('y'),('a','offline audit',2,'checkpoint-1'))
        with self.assertRaises(ValueError): self.q.finish('a',1,'x','done','old')
        self.q.finish('a',2,'y','done','receipt')
        self.assertIsNone(self.q.claim('z'))
    def test_priority(self):
        self.q.enqueue('b','offline audit 2',5)
        self.q.gate(0,100,True)
        self.assertEqual(self.q.claim('x')[0],'b')
    def test_crash_blocks(self):
        self.q.gate(0,100,True)
        self.q.claim('x')
        self.q.db.close()
        self.q=Queue(self.path)
        self.assertIsNone(self.q.claim('y'))
        with self.assertRaises(ValueError): self.q.resume('a')

if __name__=='__main__': unittest.main()
