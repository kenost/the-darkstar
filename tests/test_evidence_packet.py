import unittest

import publish


class EvidencePacketTests(unittest.TestCase):
    def test_middle_results_are_not_lost_between_intro_and_conclusion(self):
        source = ("1 Introduction\n" + "Context and prior work. " * 400 +
                  "\n2 Methods\n" + "Model specification. " * 300 +
                  "\n3 Results\n" + "We measured the source population. " * 40 +
                  "We find the recovered amplitude was half the injected amplitude in 50 simulations. " * 8 +
                  "\n4 Discussion\n" + "However, the observing span limits recovery. " * 40 +
                  "\n5 Conclusion\n" + "The result is limited by the observing span. " * 30)
        packet = publish.paper_evidence_excerpt(source)
        self.assertIn("recovered amplitude was half", packet)
        self.assertIn("observing span limits recovery", packet)
        self.assertIn("Context and prior work", packet)
        self.assertIn("CONCLUSION EXCERPT", packet)
        self.assertLess(len(packet), 100000)


if __name__ == "__main__":
    unittest.main()

class EvidenceGateTests(unittest.TestCase):
    def test_missing_pdf_extractor_stops_publication(self):
        from unittest.mock import patch
        with patch.object(publish.shutil, 'which', return_value=None):
            with self.assertRaisesRegex(RuntimeError, 'required for source verification'):
                publish.enrich_with_fulltext([{'id': '1234.56789'}])

    def test_methods_section_included(self):
        text = '1 Introduction\nContext.\n2 Methods\nThe experiment excludes nine pulsars and refits the slope.\n3 Results\nThe results are described.\n4 Conclusion\nDone.'
        self.assertIn('excludes nine pulsars', publish.paper_evidence_excerpt(text))

    def test_review_rejects_missing_or_invented_evidence(self):
        import json
        from unittest.mock import patch
        paper = {'id':'1234.56789','title':'Example','abstract':'Example', 'fulltext_excerpt':'The measured result is an observational finding with explicit assumptions.'}
        article = {'kind':'lead','title':'Example','deck':'Example','body':'Example','source_ids':[paper['id']]}
        for refs in (None, [{'article_index':0,'quote':'This fabricated evidence never existed in the paper.'}]):
            with self.subTest(refs=refs), patch.object(publish, 'gateway_text', return_value=json.dumps({'articles':[article], 'evidence_refs':refs})):
                with self.assertRaises(ValueError):
                    publish.audit_articles([article], [paper], 'Caption')

    def test_recorded_regression_examples_reconstruct_both_variants(self):
        import json
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ops'))
        import review_regression
        for date, paper_id, correct, faulty in review_regression.CASES:
            issue_path = publish.ISSUES / (date + '.json')
            if not issue_path.exists():
                continue  # Historical editions are local data, not distributed with source.
            issue = json.loads(issue_path.read_text())
            variants = review_regression.cases_for(issue, paper_id, correct, faulty)
            self.assertNotEqual(variants[0][1]['body'], variants[1][1]['body'])
