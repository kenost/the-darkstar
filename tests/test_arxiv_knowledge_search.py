import json
import unittest
from unittest.mock import patch
import requests
import publish
from ops import discover_knowledge as discovery

class ArxivKnowledgeSearchTests(unittest.TestCase):
    def feed(self):
        return ('''<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
<entry><id>https://arxiv.org/abs/2612.11111v1</id><title>Results on Lorentz invariance violation</title><summary>Lorentz invariance violation in one model.</summary></entry>
<entry><id>https://arxiv.org/abs/2612.40760v1</id><title>Introduction to Lorentz invariance violation</title><summary>Lorentz invariance violation and phenomenology.</summary><arxiv:comment>Lecture notes</arxiv:comment></entry>
<entry><id>https://evil.example/abs/2612.99999v1</id><title>Lorentz invariance violation</title><summary>Lorentz invariance violation</summary><arxiv:comment>Lecture notes</arxiv:comment></entry>
</feed>''').encode()
    def test_search_prefers_lecture_notes_and_fetches_actual_sources(self):
        class R: content=self.feed()
        selected=[]
        def enrich(papers,extract_profiles=True):
            selected.append((papers[0]['id'],extract_profiles));papers[0]['fulltext_excerpt']='A real source passage discussing the subject. '*30
        with patch.object(publish,'arxiv_api_get',return_value=R()) as api, patch.object(publish,'enrich_with_fulltext',side_effect=enrich), patch.object(discovery.time,'sleep'):
            sources=discovery.search_arxiv('Lorentz invariance violation')
        self.assertEqual(selected,[('2612.40760',False),('2612.11111',False)])
        self.assertEqual(sources[0]['url'],'https://arxiv.org/abs/2612.40760')
        self.assertIn('all:"Lorentz invariance violation"',api.call_args.args[0]['search_query'])
        self.assertFalse(any('evil' in x['url'] for x in sources))
    def test_invalid_queries_and_sources_do_not_generate_urls(self):
        with patch.object(publish,'arxiv_api_get') as api:
            self.assertEqual(discovery.search_arxiv('bad" OR all:*'),[])
        api.assert_not_called()
    def test_source_failure_stops_other_fetches(self):
        class R: content=self.feed()
        with patch.object(publish,'arxiv_api_get',return_value=R()), patch.object(publish,'enrich_with_fulltext',side_effect=RuntimeError('unavailable')) as fetch, patch.object(discovery.time,'sleep'):
            self.assertEqual(discovery.search_arxiv('Lorentz invariance violation'),[])
        self.assertEqual(fetch.call_count,1)
    def test_arxiv_can_support_article_when_nasa_unavailable(self):
        source={'url':'https://arxiv.org/abs/2612.40760','text':'Lorentz invariance violation describes a testable departure from an exact symmetry.'}
        entry={'title':'Lorentz invariance violation','description':'A technical idea.','aliases':['Lorentz invariance violation'],'updated':'2026-12-25','sections':[{'title':'Concept','paragraphs':['An explanation.']}],'sources':[{'title':'Lecture notes','url':source['url']}]}
        with patch.object(discovery,'select_concept',return_value={'term':'Lorentz invariance violation','slug':'lorentz-invariance-violation'}), patch.object(discovery,'search_nasa',side_effect=requests.Timeout()), patch.object(discovery,'search_arxiv',return_value=[source]), patch.object(discovery,'adequate_sources',return_value=True), patch.object(discovery.draft_knowledge,'draft',return_value={'draft':entry,'review':{'approved':True,'issues':[],'evidence_refs':[{'url':source['url'],'quote':source['text']}]}}):
            result=discovery.discover([{'body':'Lorentz invariance violation'},{}],{}, {},'2026-12-25')
        self.assertEqual(result['slug'],'lorentz-invariance-violation')
        self.assertEqual(result['entry']['sources'][0]['url'],source['url'])
