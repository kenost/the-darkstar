"""Append-only local trace of the editorial candidate-selection pipeline.

Each invocation writes its own JSON Lines file, so an interrupted run retains
all completed events and a rerun never overwrites the original comparison.
"""
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import uuid

_file = None
_failed = False


def start(date, previous, dry_run=False):
    global _file, _failed
    _file = None
    _failed = False
    try:
        directory = Path(os.environ.get('DARKSTAR_SELECTION_LOG_DIR', str(Path.home() / '.local/state/the-darkstar/selection')))
        directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        run = os.environ.get('DARKSTAR_ARXIV_LOG_RUN') or uuid.uuid4().hex
        if not re.fullmatch(r'[0-9a-f]{32}', run):
            run = uuid.uuid4().hex
        _file = directory / (date + '-' + run + '.jsonl')
        fd = os.open(_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        code = Path(__file__).resolve().parents[1] / 'publish.py'
        code_hash = hashlib.sha256(code.read_bytes()).hexdigest()
        record('run_start', date=date, run=run, dry_run=dry_run, policy='diversity-only-v1', code_sha256=code_hash,
               prior=[{'date':p.get('date'), 'papers':p.get('papers', [])} for p in previous])
        print('Selection trace: ' + str(_file), file=sys.stderr)
    except OSError as exc:
        _file = None
        _failed = True
        print('Selection trace unavailable: ' + type(exc).__name__, file=sys.stderr)


def record(event, **data):
    global _failed
    if _file is None or _failed:
        return
    try:
        entry = dict(data, event=event, time=datetime.datetime.now(datetime.timezone.utc).isoformat())
        encoded = (json.dumps(entry, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')
        fd = os.open(_file, os.O_WRONLY | os.O_APPEND | getattr(os, 'O_NOFOLLOW', 0))
        with os.fdopen(fd, 'ab') as f:
            f.write(encoded)
    except (OSError, ValueError, TypeError) as exc:
        _failed = True
        print('Selection trace write failed: ' + type(exc).__name__, file=sys.stderr)


def finish(outcome, error_type=None):
    record('run_finish', outcome=outcome, error_type=error_type)
