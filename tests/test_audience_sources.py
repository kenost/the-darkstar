import unittest
from unittest.mock import patch
import json

import publish


class AudienceSourcesTests(unittest.TestCase):
    def test_three_story_plan_accepts_variable_formats(self):
        candidates = [{"id": f"2612.0000{i}", "title": "Black hole result", "abstract": "A result",
                       "authors": ["A. Researcher"], "published": "2026-12-04"} for i in range(3)]
        with patch.object(publish, "gateway_text", return_value=json.dumps({"ids": [p["id"] for p in candidates],
                                                                            "kinds": ["lead", "accessible", "analysis"], "reason": "Distinct methods"})) as gateway:
            publish.plan_papers(candidates, [])
        self.assertIn("Vary accessible, analysis", gateway.call_args.args[0])
        self.assertEqual(publish.article_kinds(3, False), ["lead", "accessible", "analysis"])

    def test_bibliography_ids_require_bibliography_and_exclude_current_paper(self):
        front = "arXiv:2612.01833\n" + "body text " * 100
        tail = "\nReferences\n[1] Earlier arXiv:0905.2975v2\n[2] Self arXiv:2612.01833\n"
        self.assertEqual(publish.bibliography_arxiv_ids(front + tail, "2612.01833"), ["0905.2975"])
        self.assertEqual(publish.bibliography_arxiv_ids(front, "2612.01833"), [])

    def test_advanced_marker_only_for_new_advanced_stories(self):
        base = {"kind": "analysis", "title": "Result", "deck": "Summary", "body": "One paragraph.",
                "source": {"title": "Paper", "url": "https://arxiv.org/abs/2612.01833",
                           "authors": ["A. Researcher"], "published": "2026-12-03"}}
        self.assertIn("In depth", publish.article_html(base, "2026-12-03", 0))
        self.assertNotIn("ADVANCED", publish.article_html(base, "2026-12-03", 0))
        advanced = dict(base, audience="advanced", supporting_sources=[
            {"id": "0905.2975", "url": "https://arxiv.org/abs/0905.2975",
             "title": "Earlier paper", "published": "2009-05-19"}])
        rendered = publish.article_html(advanced, "2026-12-03", 0)
        self.assertIn("ADVANCED · research briefing", rendered)
        self.assertIn("Research cited by this paper", rendered)

    def test_profile_requires_paper_link_and_matching_name(self):
        paper = {"authors": ["Ada Example"],
                 "frontmatter_excerpt": "Ada Example https://dept.example.edu/people/ada-example"}
        class Response:
            url = "https://dept.example.edu/people/ada-example"
            content = b"<h1>Ada Example</h1><p>Professor of astrophysics</p>"
            text = content.decode()
            def raise_for_status(self):
                pass
        with patch.object(publish.requests, "get", return_value=Response()) as get:
            publish.enrich_institutional_profiles(paper)
        self.assertEqual(paper["institutional_profiles"][0]["authors"], ["Ada Example"])
        get.assert_called_once()
        paper["frontmatter_excerpt"] = "Ada Example https://example.com/people/ada-example"
        with patch.object(publish.requests, "get") as get:
            publish.enrich_institutional_profiles(paper)
        self.assertEqual(paper["institutional_profiles"], [])
        get.assert_not_called()

    def test_advanced_citation_and_two_equations_are_bounded_by_source(self):
        papers = [{"id": f"2612.0000{i}", "title": "Paper", "url": f"https://arxiv.org/abs/2612.0000{i}",
                   "authors": ["A. Researcher"], "published": "2026-12-03", "abstract": "A finding"}
                  for i in range(3)]
        papers[2]["cited_research"] = [{"id": "0905.2975", "url": "https://arxiv.org/abs/0905.2975",
                                         "title": "Earlier paper", "published": "2009-05-19", "abstract": "Earlier finding"}]
        articles = [{"kind": kind, "title": "Title", "deck": "Deck", "body": "First.\nSecond.",
                     "source_ids": [paper["id"]], "supporting_source_ids": [], "profile_source_urls": [],
                     "visual": None, "equations": []}
                    for kind, paper in zip(publish.article_kinds(3, False), papers)]
        articles[2]["supporting_source_ids"] = ["0905.2975"]
        articles[2]["equations"] = [{"latex": "E=mc^2", "after_paragraph": 0, "explanation": "Energy scaling"},
                                    {"latex": "f=1/T", "after_paragraph": 1, "explanation": "Frequency relation"}]
        payload = {"articles": articles, "image_prompt": "A compact object", "image_caption": "A concept."}
        with patch.object(publish, "gateway_text", return_value=json.dumps(payload)):
            drafted, _, _ = publish.draft_articles(papers, [], False)
        self.assertEqual(drafted[2]["audience"], "advanced")
        self.assertEqual(drafted[2]["supporting_sources"][0]["id"], "0905.2975")
        self.assertEqual(len(drafted[2]["equations"]), 2)
        articles[2]["supporting_source_ids"] = ["0905.99999"]
        with patch.object(publish, "gateway_text", return_value=json.dumps(payload)):
            with self.assertRaisesRegex(ValueError, "unverified supporting"):
                publish.draft_articles(papers, [], False)


if __name__ == "__main__":
    unittest.main()
