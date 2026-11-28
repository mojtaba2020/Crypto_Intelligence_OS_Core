"""Offline receipt adapter; no network or dispatch. Inputs require trusted GitHub retrieval."""
import json
import hashlib

BOT = 'chatgpt-codex-connector[bot]'

def mission_spec(repo, pr, head, request_id):
    return json.dumps([repo, pr, head, request_id], separators=(',', ':'))

def mission_key(spec):
    return hashlib.sha256(spec.encode()).hexdigest()

def accept(queue, spec, agent, receipt):
    repo, pr, head, request_id = json.loads(spec)
    key = mission_key(spec)
    if queue.db.execute('SELECT spec FROM mission WHERE key=?',(key,)).fetchone() != (spec,):
        raise ValueError('unknown mission')
    if (receipt.get('login'), receipt.get('repo'), receipt.get('pr'), receipt.get('head'), receipt.get('request_id')) != (BOT, repo, pr, head, request_id):
        raise ValueError('unmatched receipt')
    rid = receipt.get('id')
    if type(rid) is not int or rid <= request_id or receipt.get('state') not in ('done','failed','cancelled'):
        raise ValueError('invalid receipt')
    # Comment identity, not a Codex task ID. Historical ambiguous receipts must not be normalized as matched.
    queue.reconcile(key, agent, 'github-comment:'+str(rid), receipt['state'], json.dumps(receipt,sort_keys=True))
    return key
