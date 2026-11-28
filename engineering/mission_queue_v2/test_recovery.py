import sqlite3
import tempfile
import unittest
from pathlib import Path
from recovery import RecoveryQueue

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'queue.db'
        self.now = 1000
        self.q = RecoveryQueue(self.path, lambda: self.now)
    def tearDown(self):
        self.q.db.close()
        self.tmp.cleanup()
    def start(self):
        self.q.attest(0,100,'synthetic')
        self.assertTrue(self.q.reserve('a','audit','agent'))
    def reopen(self):
        self.q.db.close()
        self.q = RecoveryQueue(self.path, lambda: self.now)
    def test_gate(self):
        self.assertFalse(self.q.reserve('a','audit','agent'))
        for spent, quota in [(1000,100),(0,0)]:
            self.q.attest(spent,quota,'synthetic')
            self.assertFalse(self.q.reserve('a','audit','agent'))
        self.q.attest(0,100,'synthetic')
        self.now += 300
        self.assertFalse(self.q.reserve('a','audit','agent'))
    def test_uncertain(self):
        self.start()
        self.reopen()
        self.assertFalse(self.q.recovery('a')['redispatch'])
        self.assertIsNone(self.q.recovery('a')['provider_id'])
        self.assertFalse(self.q.reserve('b','audit','agent'))
    def test_checkpoint(self):
        self.start()
        self.q.bind('a','agent','job1')
        self.q.checkpoint('a','agent','job1','part1')
        self.q.checkpoint('a','agent','job1','part2')
        self.reopen()
        self.assertEqual(self.q.recovery('a'),dict(state='bound',agent='agent',provider_id='job1',checkpoint='part2',redispatch=False))
        self.assertFalse(self.q.reserve('a','audit','agent'))
    def test_identity(self):
        self.start()
        self.q.bind('a','agent','job1')
        with self.assertRaises(ValueError): self.q.checkpoint('a','agent','wrong','part1')
        with self.assertRaises(ValueError): self.q.reconcile('a','agent','wrong','done','receipt')
        self.assertIsNone(self.q.recovery('a')['checkpoint'])
    def test_stop(self):
        self.start()
        self.q.bind('a','agent','job1')
        self.q.stop('a','agent')
        self.assertFalse(self.q.reserve('b','audit','agent'))
        self.q.reconcile('a','agent','job1','cancelled','synthetic receipt')
        self.assertTrue(self.q.reserve('b','audit','agent'))
        with self.assertRaises(sqlite3.IntegrityError): self.q.bind('b','agent','job1')
    def test_append_only(self):
        self.start()
        for sql in ['DELETE FROM event','UPDATE event SET receipt=\'x\'']:
            with self.assertRaises(sqlite3.IntegrityError): self.q.db.execute(sql)
    def test_lost_ack(self):
        self.start()
        self.reopen()
        self.q.reconcile('a','agent','job1','done','synthetic receipt')
        self.assertEqual(self.q.recovery('a')['provider_id'],'job1')
        self.assertFalse(self.q.reserve('a','audit','agent'))

if __name__ == '__main__': unittest.main()
