#!/usr/bin/python3
"""Disposable v2 fixture. No SDK, credentials, sockets or AWS calls."""
import json
from pathlib import Path
import sys
import time


def reply(**fields):
    print(json.dumps(dict(protocol=2, ok=True) | fields))
    sys.exit(0)


if sys.argv[1] == 'metadata':
    assert json.loads(sys.argv[2])['protocols'] == [2]
    reply(capabilities=['read', 'plan', 'apply', 'destroy'])

assert sys.argv[1] == 'v2'
op, config = sys.argv[2:4]
kind, payload = next(iter(json.loads(config).items()))
service = {'Bucket': 's3', 'IamRole': 'iam'}[kind]
assert Path(sys.argv[0]).name == service
name = payload['name']
assert name.replace('-', '').isalnum()
path = Path('objects') / (service + '-' + name)
outputs = [dict(name='arn', value='arn:aws:s3:::' + name)] if service == 's3' else []
if op == 'read':
    if not path.exists():
        reply(exists=False)
    reply(exists=True, config=path.read_text(), outputs=outputs)
if op == 'plan':
    if len(sys.argv) == 4:
        reply(action='create')
    reply(action='noop' if json.loads(sys.argv[4]) == json.loads(config) else 'update')
assert op in ('apply', 'destroy')
with Path('events').open('a') as log:
    print(op, name, 'start', file=log)
if op == 'apply':
    if service == 's3' and Path('fail-next-s3').exists():
        Path('fail-next-s3').unlink()
        reply(ok=False, error=dict(code='InjectedFailure',message='offline fixture',retryable=False))
    # Wait for the other independent create rather than guessing its startup time.
    if name.endswith(('-reader','-retained')):
        deadline = time.monotonic() + 3
        while Path('events').read_text().count(' start') < 2 and time.monotonic() < deadline:
            time.sleep(0.02)
    path.write_text(config)
else:
    path.unlink(missing_ok=True)
with Path('events').open('a') as log:
    print(op, name, 'end', file=log)
reply(outputs=outputs)
