Local Python command: python -m unittest -v test_recovery
Result: 7 tests, OK, 0.085 seconds. Synthetic SQLite only.
Git blob hashes verified against fetched GitHub files:
- ledger.py b266db217c2e8cab23fd4cec9920a0773b33a5b2
- recovery.py 727883d9f052d10863a23ccc3051f3161ebcade9
- test_recovery.py c121ef6e8209c060a012f235f0c88131bd177179
Tested commit f9f2be7f7863ca85c1f75b368882434578f8ac8c.
No live provider dispatch, paid API, deployment, or protected data. CI not verified. Recovery reads checkpoints and blocks redispatch; no automatic external resume or authenticated provider receipts. SQLite triggers are not tamper-proof against administrators. Budget/quota attestation is manual, not a real provider spending cap. V1 previous local pass claim not verified.
