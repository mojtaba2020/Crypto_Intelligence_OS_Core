"""Offline mission ledger. No network, dispatch, or billing integration."""
import sqlite3
from contextlib import contextmanager

CAP = 1000  # USD cents

class Queue:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.executescript('''CREATE TABLE IF NOT EXISTS tasks (
          id TEXT PRIMARY KEY, spec TEXT NOT NULL, priority INTEGER NOT NULL,
          state TEXT NOT NULL DEFAULT 'queued', attempt INTEGER NOT NULL DEFAULT 0,
          agent TEXT, checkpoint TEXT, evidence TEXT);
          CREATE TABLE IF NOT EXISTS gate (id INTEGER PRIMARY KEY CHECK(id=1),
          spent INTEGER, quota INTEGER, verified INTEGER NOT NULL DEFAULT 0);
          INSERT OR IGNORE INTO gate(id) VALUES(1);''')

    @contextmanager
    def tx(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def enqueue(self, key, spec, priority=0):
        if not key or not spec:
            raise ValueError('key and spec required')
        with self.tx():
            self.db.execute('INSERT OR IGNORE INTO tasks(id,spec,priority) VALUES(?,?,?)', (key,spec,priority))
            if self.db.execute('SELECT spec,priority FROM tasks WHERE id=?',(key,)).fetchone() != (spec,priority):
                raise ValueError('idempotency conflict')

    def gate(self, spent, quota, verified=False):
        # Manual attestation only; never infer provider balance.
        if spent is not None and (type(spent) is not int or spent < 0):
            raise ValueError('invalid cents')
        if quota is not None and (type(quota) is not int or not 0 <= quota <= 100):
            raise ValueError('invalid quota')
        with self.tx():
            self.db.execute('UPDATE gate SET spent=?,quota=?,verified=? WHERE id=1',(spent,quota,int(verified is True)))

    def claim(self, agent):
        if not agent:
            raise ValueError('agent required')
        with self.tx():
            spent, quota, verified = self.db.execute('SELECT spent,quota,verified FROM gate').fetchone()
            # v1 permits only offline zero-cost tasks, never paid dispatch.
            if not verified or spent is None or spent >= CAP or not quota:
                return None
            if self.db.execute("SELECT 1 FROM tasks WHERE state='running'").fetchone():
                return None
            row = self.db.execute("SELECT id,spec,attempt,checkpoint FROM tasks WHERE state='queued' ORDER BY priority DESC,id LIMIT 1").fetchone()
            if row is None:
                return None
            key,spec,attempt,checkpoint = row
            self.db.execute("UPDATE tasks SET state='running',attempt=attempt+1,agent=? WHERE id=?",(agent,key))
            return key,spec,attempt+1,checkpoint

    def finish(self, key, attempt, agent, state, evidence):
        if state not in ('done','paused','failed') or not evidence:
            raise ValueError('state and evidence required')
        with self.tx():
            cur = self.db.execute("UPDATE tasks SET state=?,evidence=?,checkpoint=CASE WHEN ?='paused' THEN ? ELSE checkpoint END WHERE id=? AND attempt=? AND agent=? AND state='running'",(state,evidence,state,evidence,key,attempt,agent))
            if cur.rowcount != 1:
                raise ValueError('stale or invalid attempt')

    def resume(self, key):
        with self.tx():
            cur = self.db.execute("UPDATE tasks SET state='queued' WHERE id=? AND state='paused'",(key,))
            if cur.rowcount != 1:
                raise ValueError('only reconciled paused tasks may resume')
