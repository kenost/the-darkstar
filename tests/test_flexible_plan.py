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

    def recent_issue(self, date, kinds, knowledge=False):
        articles=[{'kind':k,'title':f'{k} report','deck':''} for k in kinds]
        papers=[{'title':'Pulsar timing','abstract':''} for _ in kinds]
        return {'date':date,'articles':articles,'papers':papers,'knowledge_entry':{'slug':'lisa'} if knowledge else None}

    def test_repeated_pattern_gets_a_bounded_reconsideration(self):
        previous=[self.recent_issue('2026-12-19',['lead','accessible','analysis']),self.recent_issue('2026-12-18',['lead','accessible','analysis'],True)]
        first={'ids':['0','1','2'],'kinds':['lead','accessible','analysis']}
        alt={'ids':['0','1'],'kinds':['lead','analysis']}
        with patch.object(publish,'gateway_text',side_effect=[json.dumps(first),json.dumps(alt)]) as model:
            result=publish.plan_papers(self.papers,previous)
        self.assertEqual([x['planned_kind'] for x in result],['lead','analysis'])
        self.assertEqual(model.call_count,2)
        self.assertIn('research-format sequence of both previous editions',model.call_args.args[0])
        self.assertIn('never select weak research',model.call_args.args[0].lower())

    def test_reconsideration_failure_keeps_original_valid_plan(self):
        previous=[self.recent_issue('2026-12-19',['lead','accessible','analysis']),self.recent_issue('2026-12-18',['lead','accessible','analysis'])]
        first={'ids':['0','1','2'],'kinds':['lead','accessible','analysis']}
        with patch.object(publish,'gateway_text',side_effect=[json.dumps(first),RuntimeError('model unavailable')]):
            result=publish.plan_papers(self.papers,previous)
        self.assertEqual([x['planned_kind'] for x in result],first['kinds'])

    def test_repeated_pattern_is_allowed_when_editor_retains_it(self):
        previous=[self.recent_issue('2026-12-19',['lead','accessible']),self.recent_issue('2026-12-18',['lead','accessible'])]
        plan={'ids':['0','1'],'kinds':['lead','accessible'],'reason':'No equally strong alternative'}
        with patch.object(publish,'gateway_text',side_effect=[json.dumps(plan),json.dumps(plan)]) as model:
            self.assertEqual(len(publish.plan_papers(self.papers,previous)),2)
        self.assertEqual(model.call_count,2)

    def test_invalid_initial_plan_can_be_repaired_once(self):
        bad={'ids':['0','not-a-candidate'],'kinds':['lead','accessible']}
        good={'ids':['0','1'],'kinds':['lead','analysis']}
        with patch.object(publish,'gateway_text',side_effect=[json.dumps(bad),json.dumps(good)]) as model:
            result=publish.plan_papers(self.papers,[])
        self.assertEqual([x['id'] for x in result],good['ids'])
        self.assertEqual(model.call_count,2)
        self.assertIn('previous plan was invalid',model.call_args.args[0].lower())

    def test_invalid_repair_still_stops(self):
        bad={'ids':['0','not-a-candidate'],'kinds':['lead','accessible']}
        with patch.object(publish,'gateway_text',side_effect=[json.dumps(bad),json.dumps(bad)]), self.assertRaises(ValueError):
            publish.plan_papers(self.papers,[])
