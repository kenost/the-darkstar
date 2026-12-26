import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import requests
import publish
from ops import selection_audit

class SelectionAuditTests(unittest.TestCase):
    def setUp(self):
        cache_patch = patch.object(publish.arxiv_metadata_cache, "store")
        cache_patch.start()
        self.addCleanup(cache_patch.stop)

    def test_expanded_scope_is_still_compact_object_grounded(self):
        yes=[('Shadows of black bounces in Einstein gravity','Nonlinear electrodynamics'),('Covariant quantum mechanics in curved spacetime','We study black hole horizons.'),('Hawking radiation and the event horizon','Our calculation concerns a black hole.'),('Wormhole signatures in compact gravity','We compare with a black hole.')]
        for title,abstract in yes:
            with self.subTest(title=title):self.assertTrue(publish.paper_in_scope(title,abstract))
        for title,abstract in [('Quantum gravity and cosmology','Inflation and the early universe.'),('Solar flares','An ordinary star.'),('Hawking radiation in cosmology','A cosmological horizon.')]:
            with self.subTest(title=title):self.assertFalse(publish.paper_in_scope(title,abstract))
    def test_no_observation_bonus_or_theory_word_penalty(self):
        papers=[{'id':'one','title':'Quantum black hole horizon entropy','abstract':'A model'}, {'id':'two','title':'Black hole horizon observation search measurement','abstract':'Telescope data'}]
        self.assertEqual(publish.shortlist_papers(papers,[])[0]['id'],'one')
    def test_trace_persists_raw_filtered_ranked_and_failed_feed(self):
        xml=('''<feed xmlns="http://www.w3.org/2005/Atom">
<entry><id>https://arxiv.org/abs/2612.11111v1</id><title>Quantum horizon physics</title><summary>A black hole model.</summary><published>2026-12-24T18:00:00Z</published><category term="gr-qc"/></entry>
<entry><id>https://arxiv.org/abs/2612.22222v1</id><title>Solar flare observation</title><summary>The Sun.</summary></entry>
<entry><id>https://arxiv.org/abs/2612.33333v1</id><title>Pulsar timing method</title><summary>A pulsar.</summary></entry></feed>''').encode()
        class R:
            content=xml
            def raise_for_status(self):pass
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'DARKSTAR_SELECTION_LOG_DIR':d,'DARKSTAR_ARXIV_LOG_RUN':'a'*32}), patch.object(selection_audit,'_file',None), patch.object(selection_audit,'_failed',False):
            selection_audit.start('2026-12-25',[])
            with patch.object(publish,'arxiv_api_get',side_effect=[R(),requests.Timeout('x'),R()]):
                papers=publish.fetch_papers()
            publish.shortlist_papers(papers,[])
            selection_audit.finish('completed')
            files=list(Path(d).glob('*.jsonl'));self.assertEqual(len(files),1)
            events=[json.loads(line) for line in files[0].read_text().splitlines()]
            candidates=[e for e in events if e['event']=='feed_candidate']
            rejected=next(e for e in candidates if e['id']=='2612.22222')
            self.assertFalse(rejected['in_scope'])
            first=next(e for e in candidates if e['id']=='2612.11111')
            self.assertEqual(first['scope_reason'],'theory_title_with_compact_object_context')
            self.assertEqual(first['categories'],['gr-qc'])
            self.assertTrue(any(e['event']=='feed_error' and not e['required'] for e in events))
            scores=[e for e in events if e['event']=='shortlist_decision' and e['decision']=='selected']
            self.assertEqual(len(scores),2)
            self.assertTrue(all('score' in e and 'recent_beat_penalty' in e and 'same_beat_penalty' in e for e in scores))
            self.assertEqual(events[-1]['outcome'],'completed')
    def test_broken_log_path_does_not_break_selection(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'DARKSTAR_SELECTION_LOG_DIR':str(Path(d)/'notdir'/'child')}), patch.object(selection_audit,'_file',None), patch.object(selection_audit,'_failed',False):
            (Path(d)/'notdir').write_text('x')
            selection_audit.start('2026-12-25',[])
            selection_audit.record('test')
            self.assertTrue(selection_audit._failed)

if __name__=='__main__':unittest.main()

class SelectionDecisionTests(unittest.TestCase):
    def test_editor_plan_is_traced_and_reported_reason_is_distinguished(self):
        papers=[{'id':str(i),'title':'Black hole study '+str(i),'abstract':'Study','authors':['A'],'published':'2026-12-24'} for i in range(2)]
        response={'ids':['0','1'],'kinds':['lead','analysis'],'reason':'complementary methods'}
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'DARKSTAR_SELECTION_LOG_DIR':d,'DARKSTAR_ARXIV_LOG_RUN':'b'*32}), patch.object(selection_audit,'_file',None), patch.object(selection_audit,'_failed',False):
            selection_audit.start('2026-12-25',[])
            with patch.object(publish,'gateway_text',return_value=json.dumps(response)):publish.plan_papers(papers,[])
            events=[json.loads(line) for line in next(Path(d).glob('*.jsonl')).read_text().splitlines()]
            plans=[e for e in events if e['event']=='editor_plan']
            self.assertEqual([x['stage'] for x in plans],['initial_validated','final'])
            self.assertEqual(plans[0]['reported_reason'],'complementary methods')
            self.assertEqual(plans[-1]['ids'],['0','1'])
    def test_selection_trace_run_files_never_overwrite(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'DARKSTAR_SELECTION_LOG_DIR':d},clear=False), patch.object(selection_audit,'_file',None), patch.object(selection_audit,'_failed',False):
            os.environ.pop('DARKSTAR_ARXIV_LOG_RUN',None)
            selection_audit.start('2026-12-25',[]);selection_audit.finish('failed','TimeoutError')
            selection_audit.start('2026-12-25',[]);selection_audit.finish('completed')
            self.assertEqual(len(list(Path(d).glob('*.jsonl'))),2)

class ScoreTraceTests(unittest.TestCase):
    def test_capacity_exclusions_have_effective_scores(self):
        papers=[{'id':str(i),'title':'Pulsar object'+chr(97+i//26)+chr(97+i%26),'abstract':'Pulsar'} for i in range(72)]
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'DARKSTAR_SELECTION_LOG_DIR':d,'DARKSTAR_ARXIV_LOG_RUN':'c'*32}), patch.object(selection_audit,'_file',None), patch.object(selection_audit,'_failed',False):
            selection_audit.start('2026-12-25',[])
            result=publish.shortlist_papers(papers,[])
            events=[json.loads(line) for line in next(Path(d).glob('*.jsonl')).read_text().splitlines()]
            decisions=[e for e in events if e['event']=='shortlist_decision']
            self.assertEqual(len(result),64)
            self.assertEqual(sum(e['decision']=='excluded_capacity' for e in decisions),8)
            self.assertTrue(all('score' in e and e['score']==-e['recent_beat_penalty']-e['same_beat_penalty'] for e in decisions))
