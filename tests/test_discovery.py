import json
import datetime as dt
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

    def test_homepage_seo_is_stable_and_archive_remains_dated(self):
        issue = self.issue()
        home = publish.render_issue(issue, [])
        archive = publish.render_issue(issue, [], '../../')
        self.assertIn('<title>The Darkstar | Black Holes, Neutron Stars &amp; Gravitational Waves</title>', home)
        self.assertIn('Research news and explainers on black holes', home)
        self.assertIn('href="https://thedarkstar.org/favicon.png"', home)
        data = json.loads(home.split('<script type="application/ld+json">')[1].split('</script>')[0])
        self.assertEqual((data['@type'], data['name'], data['url']), ('WebSite', 'The Darkstar', publish.CANONICAL_BASE))
        self.assertIn('<title>The Darkstar — 2026-12-03</title>', archive)
        self.assertNotIn('application/ld+json', archive)
        self.assertIn(publish.esc(issue['articles'][0]['deck']), archive)

    def test_back_issues_exclude_current_edition(self):
        current = self.issue()
        older = self.issue()
        older["date"] = "2026-12-02"
        home = publish.render_issue(current, [older])
        archive = home.split('<section class="archive"', 1)[1].split('</section>', 1)[0]
        self.assertIn('issues/2026-12-02/', archive)
        self.assertNotIn('issues/2026-12-03/', archive)
        self.assertIn('issues/2026-12-03/', home.split('<section class="archive"', 1)[0])

    def test_archive_groups_older_issues_by_calendar_week(self):
        current = self.issue()
        current["date"] = "2027-01-04"
        def dated(date):
            item = self.issue()
            item["date"] = date
            return item
        home = publish.render_issue(current, [dated("2027-01-03"), dated("2026-12-28"),
                                              dated("2026-12-27"), dated("2026-11-01")])
        archive = home.split('<section class="archive"', 1)[1].split('</section>', 1)[0]
        visible, groups = archive.split('<details', 1)
        self.assertIn('issues/2027-01-03/', visible)
        self.assertIn('issues/2026-12-28/', visible)
        self.assertNotIn('issues/2026-12-27/', visible)
        self.assertIn('issues/2026-12-27/', groups)
        self.assertIn('issues/2026-11-01/', groups)
        self.assertIn('Dec 21, 2026 – Dec 27, 2026', groups)
        self.assertNotIn('issues/2027-01-04/', archive)

    def test_story_url_is_paper_based_and_metadata_is_escaped(self):
        issue = self.issue()
        path = publish.story_path(issue, 0)
        self.assertEqual(path, "issues/2026-12-03/stories/2612.02588/")
        page = publish.render_story(issue, 0)
        self.assertIn(f'<link rel="canonical" href="{publish.CANONICAL_BASE}{path}">', page)
        self.assertIn('<h1>What &lt;b&gt; Makes a Pulsar Tick?</h1>', page)
        self.assertIn(f'<a class="name" href="{publish.CANONICAL_BASE}" aria-label="The Darkstar — latest issue">', page)
        self.assertIn('timing evidence &amp; its limits', page)
        data = json.loads(page.split('<script type="application/ld+json">')[1].split('</script>')[0])
        self.assertEqual(data["@type"], "NewsArticle")
        self.assertEqual(data["author"]["name"], "The Darkstar")
        self.assertEqual(data["citation"]["identifier"], "arXiv:2612.02588")
        self.assertEqual(data["citation"]["author"][0]["name"], "A. Researcher")
        self.assertEqual(data["citation"]["url"], "https://arxiv.org/abs/2612.02588")
        self.assertIn('name="twitter:image"', page)
        self.assertIn('property="og:image"', page)

    def test_nonlead_and_svg_use_neutral_raster_card(self):
        issue = self.issue()
        issue["articles"].append(dict(issue["articles"][0], visual_name="diagram.svg"))
        page = publish.render_story(issue, 1)
        self.assertIn('assets/social-default.png', page)
        self.assertNotIn('og:image" content="' + publish.CANONICAL_BASE + 'assets/diagram.svg', page)

    def test_lead_story_can_have_an_explanatory_visual(self):
        issue = self.issue()
        issue["articles"][0]["visual"] = {
            "type": "illustration", "prompt": "Conceptual pulsar emission geometry",
            "caption": "Illustrative geometry, not an observation.",
            "alt": "Pulsar with a light cylinder and current sheet.",
        }
        issue["articles"][0]["visual_name"] = "pulsar-emission-regions.svg"
        page = publish.render_story(issue, 0)
        self.assertIn('assets/pulsar-emission-regions.svg', page)
        self.assertIn('Illustrative geometry, not an observation.', page)

    def test_rebuild_creates_story_sitemap_feed_and_only_allowed_support_files(self):
        issue = self.issue()
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(publish, "SITE", Path(directory)):
                publish.rebuild_site([issue])
                self.assertTrue((Path(directory) / publish.story_path(issue, 0) / "index.html").is_file())
                for page in (Path(directory) / "index.html", Path(directory) / publish.story_path(issue, 0) / "index.html", Path(directory) / "knowledge" / "gaia" / "index.html", Path(directory) / "guides" / "black-holes" / "index.html", Path(directory) / "topics" / "index.html"):
                    text = page.read_text()
                    self.assertEqual(text.count('data-goatcounter="https://thedarkstar.goatcounter.com/count"'), 1)
                    self.assertIn('https://gc.zgo.at/count.js', text)
                    self.assertIn('cookieless audience measurement', text)

                sitemap = ET.parse(Path(directory) / "sitemap.xml")
                urls = [x.text for x in sitemap.getroot().iter() if x.tag.endswith("loc")]
                self.assertEqual(len(urls), 26 + 1 + len(publish.KNOWLEDGE))
                self.assertIn("https://thedarkstar.org/knowledge/gaia/", urls)
                self.assertIn(publish.story_url(issue, 0), urls)
                self.assertIn(publish.CANONICAL_BASE + "topics/black-holes/", urls)
                self.assertIn(publish.CANONICAL_BASE + "topics/white-dwarfs/", urls)
                self.assertIn(publish.CANONICAL_BASE + "topics/pulsars/", urls)
                self.assertIn(publish.CANONICAL_BASE + "topics/exotic-compact-objects/", urls)
                self.assertIn(publish.CANONICAL_BASE + "topics/accretion-disks/", urls)
                self.assertIn(publish.CANONICAL_BASE + "guides/black-holes/", urls)
                self.assertIn(publish.CANONICAL_BASE + "guides/gravitational-waves/", urls)
                self.assertIn("sitemap.xml", (Path(directory) / "robots.txt").read_text())
                self.assertIn(publish.story_url(issue, 0), (Path(directory) / "feed.xml").read_text())
                self.assertTrue((Path(directory) / "topics" / "index.html").is_file())
                self.assertTrue((Path(directory) / "topics" / "neutron-stars" / "index.html").is_file())
                self.assertTrue((Path(directory) / "guides" / "black-holes" / "index.html").is_file())
                self.assertTrue((Path(directory) / "guides" / "gravitational-waves" / "index.html").is_file())
                self.assertTrue((Path(directory) / "assets" / "guides" / "black-hole-geometry.svg").is_file())
                self.assertTrue((Path(directory) / "assets" / "guides" / "gravitational-wave-chirp.svg").is_file())
                self.assertTrue((Path(directory) / "assets" / "pulsar-emission-regions.svg").is_file())
                home = (Path(directory) / "index.html").read_text()
                edition = (Path(directory) / "issues" / issue["date"] / "index.html").read_text()
                story = (Path(directory) / publish.story_path(issue, 0) / "index.html").read_text()
                self.assertNotIn("The first paragraph.", home)
                self.assertIn(publish.esc(issue["articles"][0]["title"]), home)
                self.assertIn(publish.esc(issue["articles"][0]["deck"]), home)
                self.assertIn(publish.story_path(issue, 0), home)
                self.assertIn(f'issues/{issue["date"]}/', home)
                self.assertIn("The first paragraph.", edition)
                self.assertIn("The first paragraph.", story)
                self.assertNotIn("#story-0", (Path(directory) / "index.html").read_text().split('class="leadgrid"')[1].split('</div>')[0])

    def test_related_links_use_only_older_articles(self):
        current = self.issue()
        older = self.issue()
        older["date"] = "2026-12-01"
        older["articles"][0]["source"]["id"] = "2612.01833"
        older["articles"][0]["title"] = "A pulsar clock reveals a hidden glitch"
        self.assertIn("pulsars", publish.article_topics(current["articles"][0]))
        related = publish.related_stories([current, older], current, 0)
        self.assertEqual(related, [(older, 0)])
        page = publish.render_story(current, 0, [current, older])
        self.assertIn(publish.story_url(older, 0), page)
        self.assertIn(publish.CANONICAL_BASE + "topics/pulsars/", page)

    def test_topics_are_explicit_and_multi_label(self):
        article = self.issue()["articles"][0]
        self.assertEqual(publish.article_topics(article), ("pulsars", "timing-variability"))
        article["title"] = "Black-hole and neutron-star ringdown in gravitational waves"
        article["source"]["title"] = "Scattering around a compact object"
        self.assertEqual(publish.article_topics(article),
                         ("black-holes", "neutron-stars", "gravitational-waves", "black-hole-spacetime"))
        article["title"] = "An unusual signal"
        article["source"]["title"] = "A stellar observation"
        self.assertEqual(publish.article_topics(article), ())
        article["source"]["title"] = "White dwarf cooling with Gaia"
        self.assertEqual(publish.article_topics(article), ("white-dwarfs",))

    def test_secondary_topics_require_relevant_evidence_and_object_context(self):
        article = self.issue()["articles"][0]
        article["title"] = "Black hole accretion disk and X-ray variability"
        article["source"]["title"] = "Accretion disk variability in black holes"
        self.assertEqual(publish.article_topics(article),
                         ("black-holes", "accretion-disks", "high-energy-emission", "timing-variability"))
        article["title"] = "White dwarf cooling"
        article["source"]["title"] = "White dwarf cooling models"
        self.assertNotIn("neutron-star-interiors", publish.article_topics(article))
        article["title"] = "Boson star versus black hole waveform"
        article["source"]["title"] = "Boson-star gravitational-wave signatures"
        self.assertIn("exotic-compact-objects", publish.article_topics(article))
        self.assertIn("waveform-modelling", publish.article_topics(article))

    def test_topic_index_groups_primary_and_secondary_and_handles_empty_topic(self):
        issue = self.issue()
        page = publish.render_topic_page([issue])
        self.assertIn("Objects and signals", page)
        self.assertIn("Research themes", page)
        self.assertIn("topics/compact-binaries/", page)
        empty = publish.render_topic_page([issue], "exotic-compact-objects")
        self.assertIn("No published stories in this topic yet", empty)

    def test_topic_badges_follow_titles_before_ingresses_everywhere(self):
        issue = self.issue()
        lead = issue["articles"][0]
        lead["title"] = "Black-hole and neutron-star ringdown in gravitational waves"
        second = dict(lead, kind="accessible", title="Crab giant pulses in gravitational waves",
                      source=dict(lead["source"], id="2612.02589", title="Crab Giant Pulses"))
        issue["articles"].append(second)
        badges = publish.topic_badges(lead)
        for slug in ("black-holes", "neutron-stars", "gravitational-waves", "black-hole-spacetime"):
            self.assertIn(f'topics/{slug}/', badges)
        front = publish.render_issue(issue, [])
        self.assertIn(f'</h1>{badges}<p class="leaddeck">', front)
        self.assertIn(f'</h3>{publish.topic_badges(second)}<p>', front)
        edition = publish.render_issue(issue, [], '../../')
        self.assertIn(f'</h2>{badges}<p class="deck">', edition)
        self.assertNotIn(f'</h2>{badges}<p class="deck">', front)
        self.assertIn(publish.story_path(issue, 1), front)
        self.assertIn(publish.esc(second["deck"]), front)
        story = publish.render_story(issue, 0)
        self.assertIn(f'</h1>{badges}<p class="deck">', story)
        self.assertEqual(story.count('class="topic-badges"'), 1)
        index = publish.render_topic_page([issue])
        self.assertIn(f'</a>{badges}<p>{publish.esc(lead["deck"])}</p>', index)

    def test_rebuilt_back_issue_gets_topic_badges(self):
        issue = self.issue()
        issue["articles"][0]["title"] = "Black-hole gravitational waves"
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(publish, "SITE", Path(directory)):
                publish.rebuild_site([issue])
                dated = (Path(directory) / "issues" / issue["date"] / "index.html").read_text()
                story = (Path(directory) / publish.story_path(issue, 0) / "index.html").read_text()
                self.assertIn('topics/black-holes/', dated)
                self.assertIn('topics/gravitational-waves/', dated)
                self.assertIn('class="topic-badges"', story)

    def test_badges_have_pill_styling_and_versioned_css_on_all_page_types(self):
        css = (publish.ROOT / "public_assets" / "style.css").read_text()
        self.assertIn('.topic-badges a', css)
        self.assertIn('border-radius:999px', css)
        self.assertIn('html[data-theme="dark"] .topic-badges a', css)
        issue = self.issue()
        for page in (publish.render_issue(issue, []), publish.render_story(issue, 0),
                     publish.render_topic_page([issue]), publish.render_guides_index()):
            self.assertIn(f'style.css?v={publish.STYLE_VERSION}', page)

    def test_foundations_link_only_explicit_objects_in_source_title(self):
        article = self.issue()["articles"][0]
        article["kind"] = "accessible"
        article["audience"] = "foundations"
        article["source"]["title"] = "A magnetar's radio pulses"
        self.assertEqual(publish.article_guides(article), ("magnetars",))
        page = publish.article_html(article, "2026-12-03", 0)
        self.assertIn('guides/magnetars/', page)
        article["source"]["title"] = "A stellar observation"
        self.assertEqual(publish.article_guides(article), ())
        article["kind"] = "analysis"
        article["source"]["title"] = "A black hole model"
        self.assertEqual(publish.article_guides(article), ())

    def test_foundations_link_gravitational_wave_guide_only_when_explicit(self):
        article = self.issue()["articles"][0]
        article["kind"] = "accessible"
        article["source"]["title"] = "Gravitational-wave signal from a neutron star merger"
        self.assertEqual(publish.article_guides(article), ("gravitational-waves", "neutron-stars"))
        article["source"]["title"] = "A compact binary signal"
        self.assertEqual(publish.article_guides(article), ())

    def test_guide_history_and_canonical_metadata(self):
        page = publish.render_guide("black-holes")
        self.assertIn("Michell", page)
        self.assertIn("Oppenheimer", page)
        self.assertIn("Kerr", page)
        self.assertIn("Event Horizon Telescope", page)
        self.assertIn("photon sphere", page)
        self.assertIn('href="https://doi.org/10.1098/rstl.1784.0008"', page)
        self.assertIn('assets/guides/black-hole-geometry.svg', page)
        self.assertIn('Sources: <a href=', page)
        self.assertIn('Open diagram at full size', page)
        self.assertIn(f'<link rel="canonical" href="{publish.CANONICAL_BASE}guides/black-holes/">', page)
        self.assertNotIn('AI-assisted', publish.render_guides_index())
        self.assertNotIn('not regenerated', publish.render_guides_index())
        wave_guide = publish.render_guide("gravitational-waves")
        self.assertIn("Einstein", wave_guide)
        self.assertIn("GW150914", wave_guide)
        self.assertIn("GW170817", wave_guide)
        self.assertIn("gravitational-wave-chirp.svg", wave_guide)
        for slug in publish.GUIDES:
            guide = publish.render_guide(slug)
            self.assertIn('How the evidence developed', guide)
            self.assertGreaterEqual(guide.count('target="_blank"'), 4)
            self.assertNotIn('AI-assisted', guide)
            self.assertNotIn('not regenerated', guide)

    def test_curated_guide_data_has_valid_sources_and_relationships(self):
        self.assertEqual(set(publish.GUIDES), {"black-holes", "neutron-stars", "pulsars", "magnetars", "white-dwarfs", "gravitational-waves"})
        for slug, guide in publish.GUIDES.items():
            dt.date.fromisoformat(guide["updated"])
            self.assertGreaterEqual(len(guide["timeline"]), 4, slug)
            self.assertTrue(all(item["url"].startswith("https://") for item in guide["timeline"]))
            self.assertTrue(all(other in publish.GUIDES and other != slug for other in guide["related"]))
            self.assertTrue((publish.ROOT / "guide_assets" / guide["diagram"]["file"]).is_file())
            svg = ET.parse(publish.ROOT / "guide_assets" / guide["diagram"]["file"])
            self.assertTrue(svg.getroot().tag.endswith('svg'))
            tags = {node.tag.rsplit('}', 1)[-1] for node in svg.getroot().iter()}
            self.assertTrue({'title', 'desc'} <= tags)
            self.assertFalse({'script', 'foreignObject', 'image'} & tags)
            self.assertGreaterEqual(len(guide["physics"]), 2)
            for section in guide["physics"]:
                for paragraph in section["paragraphs"]:
                    self.assertTrue(paragraph["sources"])
                    self.assertTrue(all(source["url"].startswith("https://") for source in paragraph["sources"]))


if __name__ == "__main__":
    unittest.main()

class ImpulseSchematicTests(unittest.TestCase):
    def test_editorial_schematic_is_wellformed_and_has_no_embedded_text(self):
        diagram=publish.ROOT/'public_assets/editorial/pulsar-impulse-cancellation.svg'
        root=ET.parse(diagram).getroot()
        tags=[x.tag.split('}')[-1] for x in root.iter()]
        self.assertNotIn('text',tags)
        self.assertNotIn('script',tags)
        self.assertGreaterEqual(tags.count('circle'),3)
        self.assertTrue(any('marker-end' in x.attrib for x in root.iter()))
