"""Per-run, append-only HTTP attempt log shared by editorial subprocesses."""
import collections
import datetime
import json
import os
from pathlib import Path
import sys
import uuid
from urllib.parse import urlsplit

import requests

RUN = 'DARKSTAR_ARXIV_LOG_RUN'
PATH = 'DARKSTAR_ARXIV_LOG_PATH'
_installed = False
_attempt = None


def append(event):
    path = os.environ.get(PATH)
    if not path:
        return
    try:
        record = dict(event, run=os.environ.get(RUN), pid=os.getpid(), time=datetime.datetime.now(datetime.timezone.utc).isoformat())
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, (json.dumps(record, separators=(',', ':')) + '\n').encode())
        finally:
            os.close(fd)
    except OSError as exc:
        print('arXiv request logging failed: ' + type(exc).__name__, file=sys.stderr)


def enable():
    global _installed
    if _installed or not os.environ.get(RUN):
        return
    _installed = True
    original = requests.sessions.Session.send
    def send(session, request, **kwargs):
        u = urlsplit(request.url)
        if u.hostname not in ('arxiv.org', 'www.arxiv.org', 'export.arxiv.org'):
            return original(session, request, **kwargs)
        path = u.path
        kind = 'api' if u.hostname == 'export.arxiv.org' and path.startswith('/api/') else ('pdf' if path.startswith('/pdf/') else ('html' if path.startswith('/html/') else ('search' if path.startswith('/search') else 'other')))
        token = uuid.uuid4().hex
        event = {'event':'start','id':token,'kind':kind, 'attempt':_attempt if kind == 'api' else None}
        append(event)
        try:
            response = original(session, request, **kwargs)
        except Exception as exc:
            append({'event':'result','id':token,'kind':kind,'error':type(exc).__name__})
            raise
        append({'event':'result','id':token,'kind':kind,'status':response.status_code})
        return response
    requests.sessions.Session.send = send


def begin():
    os.environ[RUN] = uuid.uuid4().hex
    path = Path.home() / '.local/state/the-darkstar/arxiv-requests.jsonl'
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.environ[PATH] = str(path)
        enable()
        append({'event':'run_start'})
    except OSError as exc:
        print('arXiv request logging unavailable: ' + type(exc).__name__, file=sys.stderr)


def summarize():
    try:
        events = [json.loads(line) for line in Path(os.environ[PATH]).read_text().splitlines()]
        events = [e for e in events if e.get('run') == os.environ.get(RUN)]
        starts = [e for e in events if e.get('event') == 'start']
        results = [e for e in events if e.get('event') == 'result']
        counts = dict(collections.Counter(e['kind'] for e in starts))
        completed = {e['id'] for e in results}
        pending = sum(e['id'] not in completed for e in starts)
        append({'event':'run_summary','counts':counts,'unfinished':pending})
        print('arXiv request summary: ' + json.dumps(counts, sort_keys=True) + f'; unfinished={pending}', file=sys.stderr)
    except (OSError, KeyError, ValueError) as exc:
        print('arXiv request summary unavailable: ' + type(exc).__name__, file=sys.stderr)


enable()  # Inherit the parent's run ID and log in editorial worker processes.
