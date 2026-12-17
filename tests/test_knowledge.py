import unittest
import publish

class KnowledgeTests(unittest.TestCase):
    def test_entries_have_https_sources_and_valid_pages(self):
        for slug, entry in publish.KNOWLEDGE.items():
            self.assertTrue(entry['sources'])
            self.assertTrue(all(s['url'].startswith('https://') for s in entry['sources']))
            page = publish.render_knowledge(slug)
            self.assertIn('Sources</h2>', page)
            self.assertIn('knowledge/' + slug + '/', page)
    def test_matching_entry_links_but_does_not_link_unrelated(self):
        article = {'kind':'lead','title':'Gaia maps a star', 'deck':'Data', 'body':'A binary.', 'source':{'title':'Paper','url':'https://arxiv.org/abs/1234.56789','authors':['A'],'published':'2026-01-01'}}
        page = publish.article_html(article, '2026-01-01', 0)
        self.assertIn('knowledge/gaia/', page)
        self.assertNotIn('knowledge/regge-wheeler-zerilli/', page)

    def test_archived_entry_restores_page_and_issue_link(self):
        from unittest.mock import patch
        entry = {'title':'A test instrument', 'description':'Instrument background.', 'updated':'2026-12-17', 'aliases':['TESTOBS'], 'sections':[{'title':'Instrument','paragraphs':['An instrument.']}], 'sources':[{'title':'NASA','url':'https://science.nasa.gov/a'}]}
        issue = {'date':'2026-12-17','generated_at':'2026-12-17T00:00:00+00:00','cover_name':'cover.png', 'articles':[{'kind':'lead','title':'Lead','deck':'Deck','body':'Text','source':{'id':'2612.11111','title':'Paper','url':'https://arxiv.org/abs/2612.11111','authors':['A'],'published':'2026-12-17'}}], 'knowledge_entry':{'slug':'test-instrument','entry':entry}}
        with patch.dict(publish.KNOWLEDGE, {}, clear=False):
            publish.register_issue_knowledge([issue])
            self.assertIn('test-instrument', publish.KNOWLEDGE)
            self.assertIn('knowledge/test-instrument/', publish.render_issue(issue, []))
            self.assertIn('NASA', publish.render_knowledge('test-instrument'))

    def test_invalid_generated_sources_rejected(self):
        entry = {'title':'Test','description':'Test','updated':'2026-12-17','aliases':['TEST'],'sections':[{'title':'One','paragraphs':['Text']}], 'sources':[{'title':'Unsafe','url':'javascript:alert(1)'}]}
        with self.assertRaises(ValueError):
            publish.validate_knowledge_entry('test', entry)

    def test_archived_knowledge_is_in_sitemap_and_rss(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        entry = {'title':'An instrument','description':'How it works.','updated':'2026-12-17','aliases':['TESTOBS'], 'sections':[{'title':'Instrument','paragraphs':['An instrument.']}], 'sources':[{'title':'NASA','url':'https://science.nasa.gov/a'}]}
        article = {'kind':'lead','title':'Lead','deck':'Deck','body':'Text','source':{'id':'2612.11111','title':'Paper','url':'https://arxiv.org/abs/2612.11111','authors':['A'],'published':'2026-12-17'}}
        issue = {'date':'2026-12-17','generated_at':'2026-12-17T00:00:00+00:00','cover_name':'cover.png','articles':[article], 'knowledge_entry':{'slug':'test-instrument','entry':entry}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(publish,'SITE',Path(tmp)), patch.dict(publish.KNOWLEDGE, {}, clear=False):
            publish.rebuild_site([issue])
            self.assertTrue((Path(tmp)/'knowledge/test-instrument/index.html').is_file())
            self.assertIn('knowledge/test-instrument/', (Path(tmp)/'sitemap.xml').read_text())
            self.assertIn('knowledge/test-instrument/', (Path(tmp)/'feed.xml').read_text())
            self.assertIn('knowledge/test-instrument/', (Path(tmp)/'issues/2026-12-17/index.html').read_text())
