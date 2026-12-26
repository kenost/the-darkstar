import json
import tempfile
import unittest
from unittest.mock import patch
import publish
from ops import feature_research as f

class FeatureResearchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict('os.environ', {'DARKSTAR_ARXIV_CACHE_DIR': tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.lead={'id':'2612.11111','title':'Compact binary','abstract':'An unseen companion','authors':['A'], 'published':'2026-12-17','url':'https://arxiv.org/abs/2612.11111','fulltext_excerpt':'Primary paper discusses the orbit and measured mass. '*25, 'bibliography_ids':[]}
        self.other={'id':'2612.22222','title':'Companion binaries','abstract':'A related measurement','authors':['B'],'published':'2026-12-16'}
        self.evidence='The original supporting study reports a related observational result.'
    def test_no_candidate_safely_falls_back(self):
        with patch.object(publish,'enrich_cited_research'):
            self.assertIsNone(f.prepare(self.lead,[]))
    def test_hallucinated_id_is_rejected(self):
        with patch.object(publish,'enrich_cited_research'), patch.object(publish,'gateway_text',return_value=json.dumps({'question':'What causes the observed orbit?','ids':['2612.99999']})):
            with self.assertRaisesRegex(ValueError,'unverified'):
                f.prepare(self.lead,[self.other])
    def test_usable_sources_must_have_actual_verified_quotes(self):
        def enrich(ps):
            ps[0]['fulltext_excerpt']=self.evidence*10
            return ps
        plan={'question':'What causes the observed orbit?','ids':[self.other['id']]}
        review={'evidence_refs':[{'id':self.other['id'],'quote':self.evidence}]}
        with patch.object(publish,'enrich_cited_research'), patch.object(publish,'gateway_text',side_effect=[json.dumps(plan),json.dumps(review)]), patch.object(f,'resolve_metadata',return_value={self.other['id']:self.other}), patch.object(publish,'enrich_with_fulltext',side_effect=enrich), patch.object(publish,'arxiv_reading_url',return_value='https://arxiv.org/abs/2612.22222'):
            result=f.prepare(self.lead,[self.other])
        self.assertEqual(result['sources'][0]['id'],self.other['id'])
        with self.assertRaises(ValueError):
            f.verify_support([{'id':self.other['id'],'quote':'A fabricated quote that is long enough to be rejected.'}],result['sources'])
    def test_no_verified_support_is_not_a_feature(self):
        with patch.object(publish,'run_bounded_editorial_worker',return_value=None):
            self.assertFalse(publish.prepare_optional_feature(self.lead,[self.other],set()))
        self.assertNotIn('feature_question',self.lead)
    def test_validated_feature_packet_and_unverified_packet(self):
        source=dict(self.other,url='https://arxiv.org/abs/2612.22222',fulltext_excerpt=self.evidence*10)
        data={'question':'What causes the observed orbit?','sources':[source],'source_evidence_refs':[{'id':source['id'],'quote':self.evidence}]}
        with patch.object(publish,'run_bounded_editorial_worker',return_value=data):
            self.assertTrue(publish.prepare_optional_feature(self.lead,[self.other],set()))
        self.assertEqual(self.lead['feature_sources'][0]['id'],source['id'])
        del self.lead['feature_question'];del self.lead['feature_sources']
        data['source_evidence_refs'][0]['quote']='A completely invented passage of more than twenty characters.'
        with patch.object(publish,'run_bounded_editorial_worker',return_value=data):
            self.assertFalse(publish.prepare_optional_feature(self.lead,[self.other],set()))
        self.assertNotIn('feature_question',self.lead)
    def test_feature_reviewer_cannot_accept_fabricated_quote(self):
        source=dict(self.other,url='https://arxiv.org/abs/2612.22222',fulltext_excerpt=self.evidence*10)
        self.lead.update(feature_question='What causes the observed orbit?',feature_sources=[source])
        article={'kind':'lead','title':'Question','deck':'Deck','body':'Text', 'source_ids':[self.lead['id']], 'supporting_source_ids':[source['id']], 'profile_source_urls':[], 'visual':None,'equations':[], 'source':self.lead,'supporting_sources':[source]}
        response={'articles':[article], 'evidence_refs':[{'article_index':0,'quote':'Primary paper discusses the orbit and measured mass.'}], 'feature_evidence_refs':[{'id':source['id'],'quote':'A fabricated quotation longer than twenty characters.'}]}
        with patch.object(publish,'gateway_text',return_value=json.dumps(response)):
            with self.assertRaisesRegex(ValueError,'quote not found'):
                publish.audit_articles([article],[self.lead],'Caption')

    def test_feature_failure_redrafts_and_reaudits_standard_lead(self):
        lead=dict(self.lead,feature_question='Why is the companion massive?',feature_sources=[self.other])
        success=([{'kind':'lead','title':'standard'}],'cover','caption')
        with patch.object(publish,'draft_and_review',side_effect=[ValueError('bad feature source'),success]) as call:
            self.assertEqual(publish.draft_with_feature_fallback([lead],[],False,['lead']),success)
        self.assertEqual(call.call_count,2)
        self.assertNotIn('feature_question',lead)
        self.assertNotIn('feature_sources',lead)

    def test_ordinary_failure_is_not_silently_approved(self):
        with patch.object(publish,'draft_and_review',side_effect=ValueError('bad source')) as call:
            with self.assertRaises(ValueError):
                publish.draft_with_feature_fallback([self.lead],[],False,['lead'])
        self.assertEqual(call.call_count,1)

    def test_exhausted_feature_review_retries_narrow_lead(self):
        lead=dict(self.lead, feature_question='Why?', feature_sources=[self.other])
        with patch.object(publish,'draft_and_review',side_effect=[RuntimeError('Writer-reviewer loop exhausted without a verified edition'), 'verified']) as call:
            self.assertEqual(publish.draft_with_feature_fallback([lead],[],False,['lead']),'verified')
        self.assertEqual(call.call_count,2)
        self.assertNotIn('feature_question',lead)

    def test_quota_runtime_error_does_not_trigger_extra_attempt(self):
        lead=dict(self.lead, feature_question='Why?', feature_sources=[self.other])
        with patch.object(publish,'draft_and_review',side_effect=RuntimeError('quota exhausted')) as call:
            with self.assertRaisesRegex(RuntimeError,'quota'):
                publish.draft_with_feature_fallback([lead],[],False,['lead'])
        self.assertEqual(call.call_count,1)

    def test_candidate_pool_exposes_originals_without_using_deck_as_evidence(self):
        prev=[{'articles':[{'source':dict(self.other,url='https://arxiv.org/abs/2612.22222'),'deck':'A related measurement'}]}]
        got=publish.feature_candidate_pool(self.lead,[],prev)
        self.assertEqual(got[0]['id'],self.other['id'])
        self.assertNotIn('fulltext_excerpt',got[0])

    def test_inaccessible_minor_source_is_omitted_if_another_is_verified(self):
        missing={'id':'2612.33333','title':'Another candidate','abstract':'Related report','authors':['C'],'published':'2026-12-16'}
        def enrich(ps):
            if ps[0]['id']==missing['id']:
                raise RuntimeError('source unavailable')
            ps[0]['fulltext_excerpt']=self.evidence*10
            return ps
        plan={'question':'What causes the observed orbit?','ids':[missing['id'],self.other['id']]}
        review={'evidence_refs':[{'id':self.other['id'],'quote':self.evidence}]}
        with patch.object(publish,'enrich_cited_research'), patch.object(publish,'gateway_text',side_effect=[json.dumps(plan),json.dumps(review)]), patch.object(f,'resolve_metadata',return_value={missing['id']:missing,self.other['id']:self.other}), patch.object(publish,'enrich_with_fulltext',side_effect=enrich), patch.object(publish,'arxiv_reading_url',return_value='https://arxiv.org/abs/2612.22222'):
            result=f.prepare(self.lead,[missing,self.other])
        self.assertEqual([x['id'] for x in result['sources']],[self.other['id']])

    def test_feature_draft_and_audit_keep_verified_source_metadata(self):
        source=dict(self.other,url='https://arxiv.org/abs/2612.22222',fulltext_excerpt=self.evidence*10)
        self.lead.update(feature_question='What causes the observed orbit?',feature_sources=[source])
        article={'kind':'lead','title':'Question','deck':'Deck','body':'The result.\nThe other study.', 'source_ids':[self.lead['id']], 'supporting_source_ids':[source['id']], 'profile_source_urls':[], 'visual':None,'equations':[]}
        with patch.object(publish,'gateway_text',return_value=json.dumps({'articles':[article], 'image_prompt':'illustration', 'image_caption':'conceptual illustration'})):
            drafted,_,_=publish.draft_articles([self.lead],[],False,assigned_kinds=['lead'])
        self.assertEqual(drafted[0]['editorial_format'],'feature')
        self.assertNotIn('fulltext_excerpt',drafted[0]['supporting_sources'][0])
        response={'articles':drafted, 'image_caption':'conceptual', 'evidence_refs':[{'article_index':0,'quote':'Primary paper discusses the orbit and measured mass.'}], 'feature_evidence_refs':[{'id':source['id'],'quote':self.evidence}]}
        with patch.object(publish,'gateway_text',return_value=json.dumps(response)):
            checked,_=publish.audit_articles(drafted,[self.lead],'caption')
        self.assertEqual(checked[0]['feature_evidence_refs'][0]['id'],source['id'])
        self.assertIn('Research and evidence',publish.article_html(checked[0],'2026-12-17',0))

    def test_selected_source_metadata_is_resolved_from_arxiv_not_discovery_deck(self):
        class R:
            content=('''<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>https://arxiv.org/abs/2612.22222v1</id><title>Official source title</title><summary>'''+('Original research abstract with detailed results. '*4)+'''</summary><published>2026-12-16T00:00:00Z</published><author><name>Researcher</name></author></entry></feed>''').encode()
            def raise_for_status(self):pass
        with patch.object(publish,'arxiv_api_get',return_value=R()):
            record=f.resolve_metadata(['2612.22222'])['2612.22222']
        self.assertEqual(record['title'],'Official source title')
        self.assertIn('Original research abstract',record['abstract'])
        self.assertEqual(record['authors'],['Researcher'])

    def test_feature_may_link_only_verified_researcher_profiles(self):
        source=dict(self.other,url='https://arxiv.org/abs/2612.22222',fulltext_excerpt=self.evidence*10)
        link='https://example.edu/people/researcher'
        self.lead.update(feature_question='What causes the observed orbit?',feature_sources=[source],institutional_profiles=[{'url':link,'authors':['A'],'excerpt':'A researcher'}])
        article={'kind':'lead','title':'Question','deck':'Deck','body':'Text', 'source_ids':[self.lead['id']], 'supporting_source_ids':[source['id']], 'profile_source_urls':[link], 'visual':None,'equations':[]}
        payload={'articles':[article], 'image_prompt':'illustration', 'image_caption':'conceptual illustration'}
        with patch.object(publish,'gateway_text',return_value=json.dumps(payload)):
            drafted,_,_=publish.draft_articles([self.lead],[],False,assigned_kinds=['lead'])
        self.assertEqual(drafted[0]['profile_sources'][0]['url'],link)
        article['profile_source_urls']=['https://example.edu/people/someone-else']
        with patch.object(publish,'gateway_text',return_value=json.dumps(payload)):
            with self.assertRaisesRegex(ValueError,'unverified institutional profiles'):
                publish.draft_articles([self.lead],[],False,assigned_kinds=['lead'])

    def test_feature_rejects_source_not_in_candidate_pool_or_bibliography(self):
        fake=dict(self.other,id='2612.99999',url='https://arxiv.org/abs/2612.99999',fulltext_excerpt=self.evidence*10)
        data={'question':'What causes the observed orbit?','sources':[fake],'source_evidence_refs':[{'id':fake['id'],'quote':self.evidence}]}
        with patch.object(publish,'run_bounded_editorial_worker',return_value=data):
            self.assertFalse(publish.prepare_optional_feature(self.lead,[self.other],set()))
        self.assertNotIn('feature_question',self.lead)

    def test_feature_skips_when_remaining_time_is_too_short(self):
        with patch.object(publish,'run_bounded_editorial_worker') as worker:
            self.assertFalse(publish.prepare_optional_feature(self.lead,[self.other],set(),timeout=20))
        worker.assert_not_called()
