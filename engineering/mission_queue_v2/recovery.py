"""Offline checkpoint extension; no provider calls."""
from ledger import Queue

class RecoveryQueue(Queue):
    def checkpoint(self, key, agent, provider_id, evidence):
        if not evidence:
            raise ValueError('checkpoint required')
        with self.tx():
            if self.latest(key) != ('bound', agent):
                raise ValueError('not bound')
            if self.db.execute('SELECT provider_id FROM external WHERE key=?',(key,)).fetchone() != (provider_id,):
                raise ValueError('identity mismatch')
            self.append(key, 'checkpoint', agent, evidence)
            self.append(key, 'bound', agent, provider_id)

    def recovery(self, key):
        """Read-only recovery; never grants permission to redispatch."""
        with self.tx():
            state = self.latest(key)
            if state is None:
                raise ValueError('unknown mission')
            provider = self.db.execute('SELECT provider_id FROM external WHERE key=?',(key,)).fetchone()
            point = self.db.execute("SELECT receipt FROM event WHERE key=? AND state='checkpoint' ORDER BY seq DESC LIMIT 1",(key,)).fetchone()
            return dict(state=state[0], agent=state[1], provider_id=provider[0] if provider else None, checkpoint=point[0] if point else None, redispatch=False)
