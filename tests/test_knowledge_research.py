import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ops'))
import draft_knowledge

class KnowledgeResearchTests(unittest.TestCase):
    def test_bad_hosts_and_urls_rejected_before_fetch(self):
        for url in ('http://science.nasa.gov/a', 'https://science.nasa.gov.evil.test/a', 'https://127.0.0.1/a', 'https://evil@science.nasa.gov/a'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                draft_knowledge.fetch_source(url)
    def test_reference_must_be_contiguous_and_supplied(self):
        sources = [{'url':'https://science.nasa.gov/a','text':'Gaia is a European Space Agency astronomical observatory mission.'}]
        draft_knowledge.validate_references([{'url':sources[0]['url'],'quote':'a European Space Agency astronomical observatory'}], sources)
        with self.assertRaises(ValueError):
            draft_knowledge.validate_references([{'url':sources[0]['url'],'quote':'Invented source evidence with enough characters'}], sources)
