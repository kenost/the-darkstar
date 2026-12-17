import json
import unittest
from unittest.mock import patch
import publish

class FlexiblePlanTests(unittest.TestCase):
    def setUp(self):
        self.papers = [dict(id=str(i), title=f'Paper {i}', abstract='Black hole study', authors=['A', 'B'], published='2026-12-17') for i in range(6)]
    def plan(self, ids, kinds):
        with patch.object(publish, 'gateway_text', return_value=json.dumps({'ids': ids, 'kinds': kinds, 'reason': 'variety'})):
            return publish.plan_papers(self.papers, [])
    def test_two_can_include_team(self):
        self.assertEqual([p['planned_kind'] for p in self.plan(['0','1'], ['lead','people'])], ['lead','people'])
    def test_five_can_vary(self):
        self.assertEqual(len(self.plan(['0','1','2','3','4'], ['lead','analysis','accessible','analysis','people'])), 5)
    def test_invalid_assignments_fail_closed(self):
        for ids,kinds in [(['0'],['lead']), (['0','1'],['lead','lead']), (['0','1','2'],['lead','people','analysis']), (['0','0'],['lead','accessible']), (['0','1'],['lead'])]:
            with self.subTest(ids=ids,kinds=kinds), self.assertRaises(ValueError):
                self.plan(ids,kinds)

    def test_relevant_curated_knowledge_counts_as_extra_story(self):
        self.papers[0]['title'] = 'LISA measures a compact binary'
        payload = {'ids':['0','1'],'kinds':['lead','accessible'],'knowledge_slug':'lisa'}
        with patch.object(publish, 'gateway_text', return_value=json.dumps(payload)):
            self.assertEqual(publish.plan_papers(self.papers, [])[0]['planned_knowledge'], 'lisa')
        self.papers[0]['title'] = 'A compact binary'
        with patch.object(publish, 'gateway_text', return_value=json.dumps(payload)), self.assertRaisesRegex(ValueError, 'not supported'):
            publish.plan_papers(self.papers, [])

    def test_invalid_or_overfull_knowledge_selection_fails(self):
        self.papers[0]['title'] = 'LISA study'
        for ids, slug in [(['0','1'], 'not-approved'), (['0','1','2','3','4'], 'lisa')]:
            plan = {'ids':ids, 'kinds':['lead'] + ['accessible'] * (len(ids)-1), 'knowledge_slug':slug}
            with patch.object(publish, 'gateway_text', return_value=json.dumps(plan)), self.assertRaises(ValueError):
                publish.plan_papers(self.papers, [])
