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
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ops'))
        import review_regression
        for date, paper_id, correct, faulty in review_regression.CASES:
            issue = {'articles': [{'source': {'id': paper_id}, 'body': 'Before. ' + correct + ' After.'}]}
            variants = review_regression.cases_for(issue, paper_id, correct, faulty)
            self.assertNotEqual(variants[0][1]['body'], variants[1][1]['body'])

class ArxivHtmlFallbackTests(unittest.TestCase):
    @staticmethod
    def response(content, ctype='text/html', status=200):
        import requests
        class Response:
            status_code=status
            headers={'Content-Type':ctype}
            def raise_for_status(self):
                if status >= 400:
                    raise requests.HTTPError('HTTP error', response=self)
        r=Response(); r.content=content; return r
    def paper(self):
        return {'id':'2612.22595', 'title':'Spin Signatures in Polarized Black Hole Images', 'authors':['A']}
    def html(self, title='Spin Signatures in Polarized Black Hole Images'):
        return ('<html><head><title>'+title+'</title></head><body><nav>ignore this navigation</nav>'
                '<article class="ltx_document"><h1>'+title+'</h1><h2>1 Introduction</h2>'+
                ''.join('<p>Observational evidence and scientific method are explained with detailed measurements. '+str(i)+'</p>' for i in range(45))+
                '<h2>2 Results</h2><p>We find a significant physical comparison from the source.</p>'
                '<script>untrusted script must not appear</script><math><annotation>hidden annotation</annotation><mi>x</mi></math>'
                '</article></body></html>').encode()
    def test_extracts_only_original_article_and_checks_title(self):
        from unittest.mock import patch
        with patch.object(publish.requests,'get',return_value=self.response(self.html())):
            text=publish.arxiv_html_fulltext(self.paper())
        self.assertIn('significant physical comparison',text)
        self.assertNotIn('untrusted script',text)
        self.assertNotIn('ignore this navigation',text)
        self.assertNotIn('hidden annotation',text)
        with patch.object(publish.requests,'get',return_value=self.response(self.html('A Completely Different Paper'))):
            with self.assertRaisesRegex(ValueError,'title does not match'):
                publish.arxiv_html_fulltext(self.paper())
    def test_oversized_pdf_uses_valid_html_without_weakening_gate(self):
        from unittest.mock import patch
        pdf=self.response(b'%PDF'+b'x'*12_000_001,'application/pdf')
        with patch.object(publish.requests,'get',side_effect=[pdf,self.response(self.html())]), patch.object(publish.shutil,'which',return_value='/usr/bin/pdftotext'):
            result=publish.enrich_with_fulltext([self.paper()])
        self.assertIn('significant physical comparison',result[0]['fulltext_excerpt'])
    def test_pdf_rate_limit_does_not_trigger_html_request(self):
        from unittest.mock import patch
        with patch.object(publish.requests,'get',return_value=self.response(b'','application/pdf',429)) as get, patch.object(publish.shutil,'which',return_value='/usr/bin/pdftotext'):
            with self.assertRaisesRegex(RuntimeError,'Insufficient original-paper evidence'):
                publish.enrich_with_fulltext([self.paper()])
        self.assertEqual(get.call_count,1)
    def test_invalid_html_does_not_pass_as_fulltext(self):
        from unittest.mock import patch
        tiny=self.response(b'<title>Spin Signatures in Polarized Black Hole Images</title><article class="ltx_document"><p>short</p></article>')
        with patch.object(publish.requests,'get',return_value=tiny), self.assertRaises(ValueError):
            publish.arxiv_html_fulltext(self.paper())
