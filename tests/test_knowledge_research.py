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

    def test_revision_is_reaudited(self):
        import json
        from unittest.mock import patch
        source = {'url':'https://science.nasa.gov/a', 'text':'Gaia is a European Space Agency astronomical observatory mission.'}
        article = {'title':'Gaia','description':'The observatory','aliases':['Gaia'], 'sections':[{'title':'Mission','paragraphs':['Gaia is an observatory.']}], 'sources':[{'title':'NASA','url':source['url']}]}
        review1 = {'approved':False,'issues':['Remove unsupported claim'],'evidence_refs':[]}
        review2 = {'approved':True,'issues':[],'evidence_refs':[{'url':source['url'],'quote':'a European Space Agency astronomical observatory'}]}
        with patch.object(draft_knowledge.publish, 'gateway_text', side_effect=list(map(json.dumps, [article, review1, article, review2]))) as model:
            result = draft_knowledge.draft('Gaia', [source])
        self.assertTrue(result['review']['approved'])
        self.assertEqual(model.call_count, 4)
        self.assertIn('Remove unsupported claim', model.call_args_list[2].args[0])

    def test_bad_evidence_is_reaudited_not_published(self):
        import json
        from unittest.mock import patch
        source={'url':'https://science.nasa.gov/a','text':'Gaia is a European Space Agency astronomical observatory mission.'}
        article={'title':'Gaia','description':'The observatory','aliases':['Gaia'],'sections':[{'title':'Mission','paragraphs':['Gaia is an observatory.']}],'sources':[{'title':'NASA','url':source['url']}]}
        bad={'approved':True,'issues':[],'evidence_refs':[{'url':source['url'],'quote':'A fabricated quote that is definitely long enough'}]}
        good={'approved':True,'issues':[],'evidence_refs':[{'url':source['url'],'quote':'a European Space Agency astronomical observatory'}]}
        with patch.object(draft_knowledge.publish,'gateway_text',side_effect=list(map(json.dumps,[article,bad,good]))) as model:
            result=draft_knowledge.draft('Gaia',[source])
        self.assertTrue(result['review']['approved'])
        self.assertIn('Previous evidence reference was invalid',model.call_args.args[0])
