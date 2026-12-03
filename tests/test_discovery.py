import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publish


class DiscoveryTests(unittest.TestCase):
    def issue(self):
        article = {
            "kind": "lead", "title": "What <b> Makes a Pulsar Tick?",
            "deck": "A close look at the timing evidence & its limits.",
            "body": "The first paragraph.\nThe second paragraph.",
            "source": {"id": "2612.02588", "title": "Timing paper",
                       "url": "https://arxiv.org/abs/2612.02588",
                       "authors": ["A. Researcher"], "published": "2026-12-03"},
        }
        return {"date": "2026-12-03", "articles": [article],
                "generated_at": "2026-12-03T08:00:00+00:00",
                "cover_name": "cover.png"}

    def test_story_url_is_paper_based_and_metadata_is_escaped(self):
        issue = self.issue()
        path = publish.story_path(issue, 0)
        self.assertEqual(path, "issues/2026-12-03/stories/2612.02588/")
        page = publish.render_story(issue, 0)
        self.assertIn(f'<link rel="canonical" href="{publish.CANONICAL_BASE}{path}">', page)
        self.assertIn('<h1>What &lt;b&gt; Makes a Pulsar Tick?</h1>', page)
        self.assertIn('timing evidence &amp; its limits', page)
        self.assertEqual(json.loads(page.split('<script type="application/ld+json">')[1].split('</script>')[0])["citation"],
                         "https://arxiv.org/abs/2612.02588")

    def test_rebuild_creates_story_sitemap_feed_and_only_allowed_support_files(self):
        issue = self.issue()
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(publish, "SITE", Path(directory)):
                publish.rebuild_site([issue])
                self.assertTrue((Path(directory) / publish.story_path(issue, 0) / "index.html").is_file())
                sitemap = ET.parse(Path(directory) / "sitemap.xml")
                urls = [x.text for x in sitemap.getroot().iter() if x.tag.endswith("loc")]
                self.assertEqual(len(urls), 3)
                self.assertIn(publish.story_url(issue, 0), urls)
                self.assertIn("sitemap.xml", (Path(directory) / "robots.txt").read_text())
                self.assertIn(publish.story_url(issue, 0), (Path(directory) / "feed.xml").read_text())
                self.assertNotIn("#story-0", (Path(directory) / "index.html").read_text().split('class="leadgrid"')[1].split('</div>')[0])


if __name__ == "__main__":
    unittest.main()
