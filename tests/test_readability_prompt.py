import unittest
from unittest.mock import patch
import publish
from ops import draft_knowledge

class ReadabilityPromptTests(unittest.TestCase):
    def test_writer_gets_readability_without_losing_science(self):
        p={'id':'1234.56789','title':'Example','abstract':'Example','authors':['A']}
        with patch.object(publish,'gateway_text',side_effect=RuntimeError('stop')) as model:
            with self.assertRaises(RuntimeError): publish.draft_articles([p],[],False,assigned_kinds=['lead'])
        prompt=model.call_args.args[0]
        self.assertIn('main subject and verb close',prompt)
        self.assertIn('Preserve the precise scientific meaning',prompt)
    def test_reviewer_gets_readability_instruction(self):
        article={'kind':'lead','title':'Draft','deck':'Deck','body':'Text','source_ids':['1234.56789'],'supporting_source_ids':[],'visual':None,'equations':[]}
        paper={'id':'1234.56789','title':'Example','abstract':'Source'}
        with patch.object(publish,'gateway_text',side_effect=RuntimeError('stop')) as model:
            with self.assertRaises(RuntimeError): publish.audit_articles([article],[paper],'Caption')
        prompt=model.call_args.args[0]
        self.assertIn('overlong subjects',prompt)
        self.assertIn('without altering scientific meaning',prompt)
    def test_knowledge_writer_includes_readability_instruction(self):
        with patch.object(publish,'gateway_text',side_effect=RuntimeError('stop')) as model:
            with self.assertRaises(RuntimeError): draft_knowledge.draft('Example',[{'url':'https://example.org','text':'source'}])
        self.assertIn('clear natural sentence structure',model.call_args.args[0])

if __name__=='__main__':unittest.main()
