import os
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch
import publish
from ops import arxiv_metadata_cache as cache

ENTRY='''<entry xmlns="http://www.w3.org/2005/Atom"><id>http://arxiv.org/abs/2612.12345v1</id><title>Paper</title><summary>Abstract of paper</summary></entry>'''
class CacheTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.env=patch.dict(os.environ, {'DARKSTAR_ARXIV_CACHE_DIR':self.tmp.name});self.env.start();self.addCleanup(self.env.stop)
 def test_valid_cached_entry_avoids_api(self):
  cache.store([ET.fromstring(ENTRY)])
  with patch.object(publish,'arxiv_api_get',side_effect=AssertionError('unexpected network')):
   rows=publish.resolve_arxiv_metadata(['2612.12345'])
  self.assertEqual(len(rows),1)
 def test_expired_and_corrupt_entries_are_ignored(self):
  cache.store([ET.fromstring(ENTRY)]);p=cache.directory()/'2612.12345.xml'
  os.utime(p,(time.time()-cache.MAX_AGE-10,)*2);self.assertEqual(cache.get(['2612.12345']),{})
  p.write_text('<invalid');self.assertEqual(cache.get(['2612.12345']),{})
 def test_invalid_id_and_mismatched_entry_not_cached(self):
  cache.store([ET.fromstring(ENTRY.replace('http://arxiv.org','http://evil.example'))])
  self.assertEqual(cache.get(['../../etc/passwd','2612.12345']),{})
 def test_miss_gets_only_missing_id(self):
  cache.store([ET.fromstring(ENTRY)])
  from unittest.mock import Mock
  response=Mock(content=('<feed xmlns="http://www.w3.org/2005/Atom">'+ENTRY.replace('2612.12345','2612.23456')+'</feed>').encode())
  with patch.object(publish,'arxiv_api_get',return_value=response) as get:
   rows=publish.resolve_arxiv_metadata(['2612.12345','2612.23456'])
  self.assertEqual(len(rows),2);self.assertEqual(get.call_args.args[0]['id_list'],'2612.23456')
