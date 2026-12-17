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
