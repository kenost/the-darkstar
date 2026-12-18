import json
from unittest import TestCase
from unittest.mock import patch
from ops import discover_knowledge as discovery

class ConceptDiscoveryTests(TestCase):
    def setUp(self):
        self.articles = [{'title': 'A black hole', 'body': 'The model uses Schwarzschild spacetime to compute a signal.'}, {'title': 'Other', 'body': 'Other text.'}]
        self.library = {'gaia': {'title':'Gaia', 'description':'Mission', 'aliases':['Gaia observatory']}}
        self.guides = {'black-holes':{'title':'Black holes'}}
    def test_selects_exact_present_term_after_independent_check(self):
        replies = [json.dumps({'term':'schwarzschild spacetime'}), json.dumps({'duplicate':False,'reason':'distinct'})]
        with patch.object(discovery.publish,'gateway_text',side_effect=replies):
            c=discovery.select_concept(self.articles,self.library,self.guides)
        self.assertEqual(c,{'term':'Schwarzschild spacetime','slug':'schwarzschild-spacetime'})
    def test_hallucinated_term_cannot_be_selected(self):
        with patch.object(discovery.publish,'gateway_text',return_value=json.dumps({'term':'Quantum teleportation'})):
            with self.assertRaisesRegex(ValueError,'does not occur'):
                discovery.select_concept(self.articles,self.library,self.guides)
    def test_duplicates_and_uncertainty_are_not_selected(self):
        self.library['schwarzschild-spacetime']={'title':'Earlier', 'aliases':['Schwarzschild spacetime']}
        with patch.object(discovery.publish,'gateway_text',return_value=json.dumps({'term':'Schwarzschild spacetime'})) as m:
            self.assertIsNone(discovery.select_concept(self.articles,self.library,self.guides))
            self.assertEqual(m.call_count,1)
        del self.library['schwarzschild-spacetime']
        with patch.object(discovery.publish,'gateway_text',side_effect=[json.dumps({'term':'Schwarzschild spacetime'}),json.dumps({'duplicate':True,'reason':'uncertain'})]):
            self.assertIsNone(discovery.select_concept(self.articles,self.library,self.guides))
    def test_invalid_duplicate_review_is_fatal(self):
        with patch.object(discovery.publish,'gateway_text',side_effect=[json.dumps({'term':'Schwarzschild spacetime'}),json.dumps({'duplicate':'no'})]):
            with self.assertRaisesRegex(ValueError,'duplicate review'):
                discovery.select_concept(self.articles,self.library,self.guides)
    def test_search_only_fetches_nasa_results_and_relevant_text(self):
        class R:
            status_code=200;content=b'valid'
            def raise_for_status(self):pass
            def json(self):return [{'url':'https://science.nasa.gov.evil.test/a'},{'url':'https://science.nasa.gov/a'},{'url':'http://science.nasa.gov/b'},{'url':'https://science.nasa.gov/c'}]
        def fetch(url):
            return {'url':url,'text':'Schwarzschild theory describes spacetime.' if url.endswith('/a') else 'unrelated'}
        with patch.object(discovery.requests,'get',return_value=R()), patch.object(discovery.draft_knowledge,'fetch_source',side_effect=fetch) as f:
            sources=discovery.search_nasa('Schwarzschild spacetime')
        self.assertEqual([x['url'] for x in sources],['https://science.nasa.gov/a'])
        self.assertEqual(f.call_count,2)
    def test_reviewed_result_only_uses_exact_curated_alias(self):
        entry={'title':'Schwarzschild','description':'A solution','sections':[{'title':'Geometry','paragraphs':['A result.']}], 'sources':[{'title':'NASA','url':'https://science.nasa.gov/a'}], 'aliases':['invented']}
        with patch.object(discovery,'select_concept',return_value={'term':'Schwarzschild spacetime','slug':'schwarzschild-spacetime'}), patch.object(discovery,'search_nasa',return_value=[{'url':'https://science.nasa.gov/a','text':'x'}]), patch.object(discovery.draft_knowledge,'draft',return_value={'draft':entry,'review':{'approved':True}}):
            item=discovery.discover(self.articles,self.library,self.guides,'2026-12-18')
        self.assertEqual(item['entry']['aliases'],['Schwarzschild spacetime'])
        self.assertEqual(item['entry']['updated'],'2026-12-18')
    def test_no_source_abstains_without_drafting(self):
        with patch.object(discovery,'select_concept',return_value={'term':'Schwarzschild spacetime','slug':'schwarzschild-spacetime'}), patch.object(discovery,'search_nasa',return_value=[]), patch.object(discovery.draft_knowledge,'draft') as draft:
            self.assertIsNone(discovery.discover(self.articles,self.library,self.guides,'2026-12-18'))
            draft.assert_not_called()
    def test_long_dash_normalization(self):
        self.assertEqual(discovery.concept_slug('Regge–Wheeler'), 'regge-wheeler')
