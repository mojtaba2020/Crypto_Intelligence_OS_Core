"""Offline V2 dispatch ledger; never calls a provider."""
import sqlite3
import time
from contextlib import contextmanager

class Queue:
    def __init__(self, path, clock=time.time):
        self.clock = clock
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.executescript("""
        PRAGMA recursive_triggers=ON;
        CREATE TABLE IF NOT EXISTS mission(
          key TEXT PRIMARY KEY, spec TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS event(
          seq INTEGER PRIMARY KEY, key TEXT NOT NULL, state TEXT NOT NULL,
          agent TEXT NOT NULL, receipt TEXT NOT NULL, stamp REAL NOT NULL);
        CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON event
          BEGIN SELECT RAISE(ABORT,'append only'); END;
        CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON event
          BEGIN SELECT RAISE(ABORT,'append only'); END;
        CREATE TABLE IF NOT EXISTS external(
          key TEXT PRIMARY KEY, provider_id TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS gate(
          id INTEGER PRIMARY KEY CHECK(id=1), spent INTEGER, quota INTEGER,
          stamp REAL, evidence TEXT);
        """)
    @contextmanager
    def tx(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
    def attest(self, spent, quota, evidence):
        if type(spent) is not int or spent < 0 or type(quota) is not int or not 0 <= quota <= 100 or not evidence:
            raise ValueError("invalid attestation")
        with self.tx():
            self.db.execute("INSERT OR REPLACE INTO gate VALUES(1,?,?,?,?)",(spent,quota,self.clock(),evidence))
    def allowed(self):
        row = self.db.execute("SELECT spent,quota,stamp FROM gate").fetchone()
        return bool(row and row[0]<1000 and row[1]>0 and 0<=self.clock()-row[2]<300)
    def latest(self,key):
        return self.db.execute("SELECT state,agent FROM event WHERE key=? ORDER BY seq DESC LIMIT 1",(key,)).fetchone()
    def append(self,key,state,agent,receipt):
        self.db.execute("INSERT INTO event(key,state,agent,receipt,stamp) VALUES(?,?,?,?,?)",(key,state,agent,receipt,self.clock()))
    def reserve(self,key,spec,agent):
        if not all((key,spec,agent)):
            raise ValueError("missing identity")
        with self.tx():
            old=self.db.execute("SELECT spec FROM mission WHERE key=?",(key,)).fetchone()
            if old:
                if old[0]!=spec: raise ValueError("key conflict")
                return False
            if not self.allowed(): return False
            if self.db.execute("SELECT 1 FROM event e WHERE e.seq=(SELECT MAX(seq) FROM event WHERE key=e.key) AND e.state IN ('reserved','bound','stop_requested')").fetchone(): return False
            self.db.execute("INSERT INTO mission VALUES(?,?)",(key,spec))
            self.append(key,'reserved',agent,'dispatch intent only')
            return True
    def bind(self,key,agent,provider_id):
        if not provider_id: raise ValueError("missing provider id")
        with self.tx():
            if self.latest(key)!=('reserved',agent): raise ValueError("invalid reservation")
            self.db.execute("INSERT INTO external VALUES(?,?)",(key,provider_id))
            self.append(key,'bound',agent,provider_id)
    def stop(self,key,agent):
        with self.tx():
            if self.latest(key)!=('bound',agent): raise ValueError("not bound")
            self.append(key,'stop_requested',agent,'request only')
    def reconcile(self,key,agent,provider_id,terminal,evidence):
        if terminal not in ('done','cancelled','failed') or not evidence or not provider_id:
            raise ValueError("terminal evidence required")
        with self.tx():
            old=self.latest(key)
            if old not in [('reserved',agent),('bound',agent),('stop_requested',agent)]: raise ValueError("invalid state")
            bound=self.db.execute("SELECT provider_id FROM external WHERE key=?",(key,)).fetchone()
            if bound and bound[0]!=provider_id: raise ValueError("identity mismatch")
            if not bound: self.db.execute("INSERT INTO external VALUES(?,?)",(key,provider_id))
            self.append(key,terminal,agent,evidence)
