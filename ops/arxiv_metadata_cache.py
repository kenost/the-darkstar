"""Bounded, local cache of arXiv Atom entries; never caches search feeds or full text."""
import os
from pathlib import Path
import re
import tempfile
import time
import xml.etree.ElementTree as ET

ATOM = {'a': 'http://www.w3.org/2005/Atom'}
MAX_AGE = 24 * 3600

def directory():
    return Path(os.environ.get('DARKSTAR_ARXIV_CACHE_DIR', str(Path.home() / '.local/state/the-darkstar/arxiv-metadata')))

def identifier(entry):
    url = entry.findtext('a:id', '', ATOM)
    m = re.fullmatch(r'https?://(?:export\.)?arxiv\.org/abs/(\d{4}\.\d{4,5})(?:v\d+)?', url)
    return m.group(1) if m else None

def store(entries):
    try:
        d = directory(); d.mkdir(parents=True, exist_ok=True, mode=0o700)
        for entry in entries:
            ident = identifier(entry)
            if not ident or not entry.findtext('a:title', '', ATOM).strip() or not entry.findtext('a:summary', '', ATOM).strip():
                continue
            data = ET.tostring(entry, encoding='utf-8')
            if len(data) > 250000: continue
            fd, name = tempfile.mkstemp(prefix='.entry-', dir=d)
            try:
                with os.fdopen(fd, 'wb') as f: f.write(data)
                os.replace(name, d / (ident + '.xml'))
            finally:
                if os.path.exists(name): os.unlink(name)
    except OSError:
        pass  # Caching is optional and cannot prevent source checks.

def get(ids):
    found = {}
    for ident in ids:
        if not re.fullmatch(r'\d{4}\.\d{4,5}', ident): continue
        p = directory() / (ident + '.xml')
        try:
            stat = p.stat()
            if not 0 <= time.time() - stat.st_mtime <= MAX_AGE or stat.st_size > 250000: continue
            entry = ET.fromstring(p.read_bytes())
            if identifier(entry) == ident and entry.findtext('a:title', '', ATOM).strip() and entry.findtext('a:summary', '', ATOM).strip(): found[ident] = entry
        except (OSError, ET.ParseError): pass
    return found
