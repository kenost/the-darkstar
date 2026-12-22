import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class RequestLogTests(unittest.TestCase):
    def test_subprocess_logs_results_and_unfinished_without_network(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / 'requests.jsonl')
            env = dict(os.environ, DARKSTAR_ARXIV_LOG_RUN='test-run', DARKSTAR_ARXIV_LOG_PATH=path)
            code = '''
import requests
from requests.adapters import BaseAdapter
from ops import arxiv_request_log as log
class Mock(BaseAdapter):
 def send(self, request, **kwargs):
  r=requests.Response(); r.status_code=429; r.url=request.url; r.request=request; return r
 def close(self): pass
s=requests.Session(); s.mount('https://', Mock()); log._attempt=2
s.get('https://export.arxiv.org/api/query?private=hidden')
s.get('https://arxiv.org/pdf/1234.56789')
log.append({'event':'start','id':'unfinished','kind':'html'})
log.summarize()
'''
            run = subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            raw = Path(path).read_text()
            self.assertNotIn('private=hidden', raw)
            events = [json.loads(line) for line in raw.splitlines()]
            self.assertEqual([x['kind'] for x in events if x['event']=='start'], ['api','pdf','html'])
            self.assertEqual([x['status'] for x in events if x['event']=='result'], [429,429])
            self.assertEqual(events[0]['attempt'], 2)
            self.assertEqual(events[-1]['unfinished'], 1)
            self.assertEqual(events[-1]['counts'], {'api':1,'pdf':1,'html':1})

if __name__ == '__main__': unittest.main()
