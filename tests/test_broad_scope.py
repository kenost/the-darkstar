import json
import unittest
from unittest.mock import patch
import publish

class BroadScopeTests(unittest.TestCase):
    def test_subject_can_be_in_abstract_not_title(self):
        samples=[('Effect of local dissipative tails on asymptotic observables','Local dissipative tails first enter nonspinning compact-binary dynamics.'),('A Sharp Threshold for Extremal Characteristic Gluing','Characteristic gluing to extremal Reissner-Nordström black holes.'),('Late-time asymptotics for cold extremal Reissner--Nordström--de Sitter','We consider a black hole spacetime.')]
        for title,abstract in samples:
            with self.subTest(title=title):self.assertTrue(publish.scope_decision(title,abstract,['gr-qc'])[0])
    def test_general_gw_and_core_collapse_methods_pass_screen(self):
        for title,abstract in [('Fractional Bayes Factor in Gravitational-Wave Model Comparisons','We compare models.'),('Weighing Models with Gravitational Waves under Prior Uncertainty','Prior choice matters.'),('MLP Classification of cWB Triggers for Core-Collapse Supernovae Searches with a Single LIGO Detector','A machine learning search.')]:
            with self.subTest(title=title):self.assertTrue(publish.paper_in_scope(title,abstract))
    def test_scope_is_still_bounded(self):
        for title,abstract in [('Quantum gravity and cosmology','Inflation and the early universe.'),('Solar flares','An ordinary star.'),('Protein dynamics','A new cellular imaging method.')]:
            with self.subTest(title=title):self.assertFalse(publish.paper_in_scope(title,abstract))
    def test_categories_reach_editor(self):
        papers=[{'id':str(i),'title':'Article '+str(i),'abstract':'Research','authors':['A'],'published':'2026-12-24','categories':['gr-qc','math-ph']} for i in range(2)]
        response={'ids':['0','1'],'kinds':['lead','analysis']}
        with patch.object(publish,'gateway_text',return_value=json.dumps(response)) as model:publish.plan_papers(papers,[])
        self.assertIn('"categories": ["gr-qc", "math-ph"]',model.call_args.args[0])
        self.assertIn('broad first-screen match does not establish relevance or quality',model.call_args.args[0])
    def test_safe_modern_and_legacy_arxiv_ids(self):
        for ident in ('2612.40760','gr-qc/0102034','hep-th/9901001'):self.assertTrue(publish.valid_arxiv_id(ident))
        for ident in ('../etc/passwd','gr-qc/../../abc','https://arxiv.org/abs/1234.56789',''):self.assertFalse(publish.valid_arxiv_id(ident))
