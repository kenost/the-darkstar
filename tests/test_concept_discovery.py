import json
from unittest import TestCase
from unittest.mock import patch
from ops import discover_knowledge as discovery

class ConceptDiscoveryTests(TestCase):
    def setUp(self):
        arxiv_patch = patch.object(discovery, 'search_arxiv', return_value=[])
        arxiv_patch.start()
        self.addCleanup(arxiv_patch.stop)
        self.articles = [{'title': 'A black hole', 'body': 'The model uses Schwarzschild spacetime to compute a signal.'}, {'title': 'Other', 'body': 'Other text.'}]
        self.library = {'gaia': {'title':'Gaia', 'description':'Mission', 'aliases':['Gaia observatory']}}
        self.guides = {'black-holes':{'title':'Black holes'}}
    def test_selects_exact_present_term_after_independent_check(self):
        replies = [json.dumps({'term':'schwarzschild spacetime'}), json.dumps({'duplicate':False,'appropriate':True,'reason':'distinct'})]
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
        with patch.object(discovery.publish,'gateway_text',side_effect=[json.dumps({'term':'Schwarzschild spacetime'}),json.dumps({'duplicate':True,'appropriate':True,'reason':'uncertain'})]):
            self.assertIsNone(discovery.select_concept(self.articles,self.library,self.guides))
    def test_invalid_duplicate_review_is_fatal(self):
        with patch.object(discovery.publish,'gateway_text',side_effect=[json.dumps({'term':'Schwarzschild spacetime'}),json.dumps({'duplicate':'no'})]):
            with self.assertRaisesRegex(ValueError,'concept-quality review'):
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
        with patch.object(discovery,'select_concept',return_value={'term':'Schwarzschild spacetime','slug':'schwarzschild-spacetime'}), patch.object(discovery,'search_nasa',return_value=[{'url':'https://science.nasa.gov/a','text':'x'}]), patch.object(discovery,'adequate_sources',return_value=True), patch.object(discovery.draft_knowledge,'draft',return_value={'draft':entry,'review':{'approved':True}}):
            item=discovery.discover(self.articles,self.library,self.guides,'2026-12-18')
        self.assertEqual(item['entry']['aliases'],['Schwarzschild spacetime'])
        self.assertEqual(item['entry']['updated'],'2026-12-18')
    def test_no_source_abstains_without_drafting(self):
        with patch.object(discovery,'select_concept',return_value={'term':'Schwarzschild spacetime','slug':'schwarzschild-spacetime'}), patch.object(discovery,'search_nasa',return_value=[]), patch.object(discovery.draft_knowledge,'draft') as draft:
            self.assertIsNone(discovery.discover(self.articles,self.library,self.guides,'2026-12-18'))
            draft.assert_not_called()
    def test_long_dash_normalization(self):
        self.assertEqual(discovery.concept_slug('Regge–Wheeler'), 'regge-wheeler')

    def test_optional_step_does_not_run_if_no_room_or_existing_article(self):
        with patch.object(discovery.publish, 'run_concept_worker') as worker:
            self.assertIsNone(discovery.publish.discover_optional_knowledge([{}]*5, None, '2026-12-18'))
            existing={'slug':'existing'}
            self.assertIs(discovery.publish.discover_optional_knowledge([{},{}], existing, '2026-12-18'), existing)
            self.assertIsNone(discovery.publish.discover_optional_knowledge([{},{}], None, '2026-12-18', timeout=30))
            worker.assert_not_called()
    def test_failure_does_not_block_research_edition(self):
        with patch.object(discovery.publish, 'run_concept_worker', side_effect=TimeoutError('timed out')):
            self.assertIsNone(discovery.publish.discover_optional_knowledge([{},{}], None, '2026-12-18'))
    def test_optional_step_receives_two_articles_and_validates_result(self):
        entry={'slug':'schwarzschild-spacetime', 'entry':{'title':'Schwarzschild spacetime','description':'A geometry','updated':'2026-12-18','aliases':['Schwarzschild spacetime'],'sections':[{'title':'Geometry','paragraphs':['A result.']}], 'sources':[{'title':'NASA','url':'https://science.nasa.gov/a'}]},'audit':{'approved':True,'issues':[],'evidence_refs':[{'url':'https://science.nasa.gov/a','quote':'A supporting source quotation'}]}}
        articles=self.articles+[{'body':'three'}]
        with patch.object(discovery.publish, 'run_concept_worker', return_value=entry) as worker:
            self.assertIs(discovery.publish.discover_optional_knowledge(articles, None, '2026-12-18'), entry)
        self.assertEqual(worker.call_args.args[0],articles)
        with patch.object(discovery.publish, 'run_concept_worker', return_value={**entry, 'audit':{'approved':False}}):
            self.assertIsNone(discovery.publish.discover_optional_knowledge(articles, None, '2026-12-18'))
    def test_timeout_terminates_only_worker_process_group(self):
        import subprocess
        from unittest.mock import Mock
        p=Mock(pid=1234,returncode=None)
        p.communicate.side_effect=[subprocess.TimeoutExpired('worker',1),('', '')]
        with patch.object(discovery.publish.subprocess,'Popen',return_value=p), patch.object(discovery.publish.os,'killpg') as kill:
            with self.assertRaises(TimeoutError):
                discovery.publish.run_concept_worker(self.articles,self.library,self.guides,'2026-12-18',[],1)
        kill.assert_called_once_with(1234,discovery.publish.signal.SIGTERM)
    def test_worker_failure_preserves_phase_and_start_of_error(self):
        from unittest.mock import Mock
        p = Mock(pid=1234, returncode=1)
        p.communicate.return_value = ('', 'CONCEPT phase=draft_and_review attempt=1\nKNOWLEDGE phase=review attempt=3 approved=false reason=Missing context\nValueError: Independent review did not approve candidate')
        with patch.object(discovery.publish.subprocess, 'Popen', return_value=p):
            with self.assertRaisesRegex(RuntimeError, 'phase=review attempt=3.*Missing context'):
                discovery.publish.run_concept_worker(self.articles,self.library,self.guides,'2026-12-18',[],10)

    def test_worker_timeout_preserves_last_phase(self):
        import subprocess
        from unittest.mock import Mock
        p = Mock(pid=1234, returncode=None)
        p.communicate.side_effect = [subprocess.TimeoutExpired('worker',1), ('', 'CONCEPT phase=source_review attempt=1\n')]
        with patch.object(discovery.publish.subprocess,'Popen',return_value=p), patch.object(discovery.publish.os,'killpg'):
            with self.assertRaisesRegex(TimeoutError, 'phase=source_review'):
                discovery.publish.run_concept_worker(self.articles,self.library,self.guides,'2026-12-18',[],1)

    def test_paper_sources_are_real_ids_and_contain_term(self):
        papers=[{'id':'2612.25353','fulltext_excerpt':'Bondi radius ' + 'physics '*100}, {'id':'evil/path','fulltext_excerpt':'Bondi radius ' + 'physics '*100}, {'id':'2612.00001','fulltext_excerpt':'different '*100}]
        found=discovery.supporting_papers(papers,'Bondi radius')
        self.assertEqual([x['url'] for x in found],['https://arxiv.org/abs/2612.25353'])
    def test_source_assessment_requires_real_quote(self):
        sources=[{'url':'https://science.nasa.gov/a','text':'The Bondi radius is a characteristic scale set by the gas and gravity.'}]
        with patch.object(discovery.publish,'gateway_text',return_value=json.dumps({'adequate':True,'evidence_refs':[{'url':sources[0]['url'],'quote':'The Bondi radius is a characteristic scale'}]})):
            self.assertTrue(discovery.adequate_sources('Bondi radius',sources))
        with patch.object(discovery.publish,'gateway_text',return_value=json.dumps({'adequate':True,'evidence_refs':[{'url':sources[0]['url'],'quote':'An invented statement longer than twenty characters'}]})):
            with self.assertRaises(ValueError):
                discovery.adequate_sources('Bondi radius',sources)
    def test_inadequate_source_skips_draft(self):
        with patch.object(discovery,'select_concept',return_value={'term':'Bondi radius','slug':'bondi-radius'}), patch.object(discovery,'search_nasa',return_value=[{'url':'https://science.nasa.gov/a','text':'passing mention'}]), patch.object(discovery,'adequate_sources',return_value=False), patch.object(discovery.draft_knowledge,'draft') as draft:
            self.assertIsNone(discovery.discover(self.articles,self.library,self.guides,'2026-12-18'))
            draft.assert_not_called()

    def test_generic_phrase_rejected_by_independent_review(self):
        replies=[json.dumps({'term':'Schwarzschild spacetime'}),json.dumps({'duplicate':False,'appropriate':False,'reason':'not suitable'})]
        with patch.object(discovery.publish,'gateway_text',side_effect=replies):
            self.assertIsNone(discovery.select_concept(self.articles,self.library,self.guides))

    def test_end_to_end_proposal_source_audit_and_entry(self):
        source={'url':'https://science.nasa.gov/a', 'text':'Schwarzschild spacetime describes a nonrotating spherical vacuum geometry.'}
        article={'title':'Schwarzschild spacetime', 'description':'A geometry.', 'aliases':['bad alias'], 'sections':[{'title':'Geometry','paragraphs':['It describes a nonrotating spherical vacuum geometry.']}], 'sources':[{'title':'NASA','url':source['url']}]}
        ref={'url':source['url'],'quote':'Schwarzschild spacetime describes a nonrotating spherical vacuum geometry.'}
        replies=[{'term':'Schwarzschild spacetime'},{'duplicate':False,'appropriate':True,'reason':'distinct'}, {'adequate':True,'evidence_refs':[ref]},article,{'approved':True,'issues':[],'evidence_refs':[ref]}]
        with patch.object(discovery.publish,'gateway_text',side_effect=[json.dumps(x) for x in replies]), patch.object(discovery,'search_nasa',return_value=[source]):
            entry=discovery.discover(self.articles,self.library,self.guides,'2026-12-18')
        self.assertEqual(entry['slug'],'schwarzschild-spacetime')
        self.assertEqual(entry['entry']['aliases'],['Schwarzschild spacetime'])
        self.assertTrue(entry['audit']['approved'])

    def test_worker_result_cannot_create_links_for_absent_phrase(self):
        entry={'slug':'other-concept','entry':{'title':'Other concept','description':'A geometry','updated':'2026-12-18','aliases':['Other concept'],'sections':[{'title':'Geometry','paragraphs':['A result.']}], 'sources':[{'title':'NASA','url':'https://science.nasa.gov/a'}]},'audit':{'approved':True,'issues':[],'evidence_refs':[{'url':'https://science.nasa.gov/a','quote':'A supporting source quotation'}]}}
        with patch.object(discovery.publish,'run_concept_worker',return_value=entry):
            self.assertIsNone(discovery.publish.discover_optional_knowledge(self.articles,None,'2026-12-18'))

    def test_timeout_escalates_to_kill_if_worker_ignores_term(self):
        import signal, subprocess
        from unittest.mock import Mock, call
        process=Mock(pid=1234,returncode=None)
        process.communicate.side_effect=[subprocess.TimeoutExpired('worker',1),subprocess.TimeoutExpired('worker',3),('', '')]
        with patch.object(discovery.publish.subprocess,'Popen',return_value=process), patch.object(discovery.publish.os,'killpg') as kill:
            with self.assertRaises(TimeoutError):
                discovery.publish.run_concept_worker(self.articles,self.library,self.guides,'2026-12-18',[],1)
        self.assertEqual(kill.call_args_list,[call(1234,signal.SIGTERM),call(1234,signal.SIGKILL)])
