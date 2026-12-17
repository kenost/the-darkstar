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
