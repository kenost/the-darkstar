import unittest
from unittest.mock import patch

import publish


class ProfileSelectionTests(unittest.TestCase):
    def test_replaces_single_author_team_slot_with_documented_collaboration(self):
        lead = {"id": "lead", "authors": ["A", "B"]}
        single = {"id": "single", "authors": ["C"]}
        good = {"id": "good", "authors": ["D", "E", "F"]}
        papers = [lead, single]

        def history(paper):
            paper["team_history"] = [{"id": "prior-1"}, {"id": "prior-2"}] if paper is good else []
            paper["individual_history"] = []

        with patch.object(publish, "enrich_team_history", side_effect=history):
            self.assertTrue(publish.select_profile_paper(papers, [lead, single, good]))
        self.assertEqual([paper["id"] for paper in papers], ["lead", "good"])

    def test_no_supported_team_allows_research_only_edition(self):
        lead = {"id": "lead", "authors": ["A", "B"]}
        weak = {"id": "weak", "authors": ["C", "D"]}
        papers = [lead, weak]

        def no_history(paper):
            paper["team_history"] = []
            paper["individual_history"] = []

        with patch.object(publish, "enrich_team_history", side_effect=no_history):
            self.assertFalse(publish.select_profile_paper(papers, [lead, weak]))
        self.assertEqual(publish.article_kinds(4, False), ["lead", "accessible", "analysis", "accessible"])


if __name__ == "__main__":
    unittest.main()

class SelectedProfileFallbackTests(unittest.TestCase):
    def test_selected_alternative_checked_before_profile_fallback(self):
        lead={'id':'lead','authors':['A','B']}
        earlier={'id':'earlier','authors':['C','D']}
        last={'id':'last','authors':['E','F']}
        papers=[lead,earlier,last]
        def history(paper):
            paper['team_history']=[{'id':'prior1'},{'id':'prior2'}] if paper['id']=='earlier' else []
            paper['individual_history']=[]
        with patch.object(publish,'enrich_team_history',side_effect=history):
            self.assertTrue(publish.select_profile_paper(papers,[]))
        self.assertEqual(papers[0]['id'],'lead')
        self.assertEqual(papers[-1]['id'],'earlier')
