import unittest
from unittest.mock import patch
import requests

import publish


class EditorialDiversityTests(unittest.TestCase):
    def setUp(self):
        cache_patch = patch.object(publish.arxiv_metadata_cache, "store")
        cache_patch.start()
        self.addCleanup(cache_patch.stop)
        self.sleep = patch.object(publish.time, "sleep").start()
        self.addCleanup(patch.stopall)
        publish._last_arxiv_api_request = None

    def test_white_dwarfs_are_in_scope_without_broadening_to_all_stars(self):
        self.assertTrue(publish.paper_in_scope("White dwarf crystallization", "Gaia observations"))
        self.assertTrue(publish.paper_in_scope("White-dwarf merger", "A compact remnant"))
        self.assertTrue(publish.paper_in_scope("Cataclysmic variable outburst", "A white dwarf accretes gas"))
        self.assertTrue(publish.paper_in_scope("Gravitational waves from a binary", "Two white dwarfs inspiral"))
        self.assertFalse(publish.paper_in_scope("Cataclysmic variable outburst", "A source of unknown type"))
        for title in ("Boson star structure", "Strange star oscillations",
                      "Quark-star mergers", "Proca stars in gravity", "Gravastar spectra"):
            self.assertTrue(publish.paper_in_scope(title, "A hypothetical compact object"), title)
        self.assertTrue(publish.paper_in_scope("Gravitational waves from a binary", "Two boson stars inspiral"))
        self.assertFalse(publish.paper_in_scope("Solar flares", "Activity on an ordinary star"))

    def test_white_dwarfs_get_their_own_recent_beat(self):
        self.assertEqual(publish.research_theme({"title": "White dwarf cooling"}),
                         "white dwarfs and their binaries")
        self.assertEqual(publish.research_theme({"title": "Neutron star cooling"}),
                         "neutron-star interiors")
        self.assertEqual(publish.research_theme({"title": "Boson star oscillations"}),
                         "speculative compact objects")

    def test_feed_fetch_includes_stellar_category_and_white_dwarf_only_paper(self):
        entries = []
        for i, title in enumerate(("White dwarf crystallization", "Neutron star cooling",
                                   "Black hole accretion", "Boson star structure")):
            entries.append(f'<entry><id>https://arxiv.org/abs/2612.0000{i}</id>'
                           f'<title>{title}</title><summary>Compact-object study</summary>'
                           '<published>2026-12-06T00:00:00Z</published>'
                           '<author><name>Test Author</name></author></entry>')
        class Response:
            status_code = 200
            content = ('<feed xmlns="http://www.w3.org/2005/Atom">' + ''.join(entries) + '</feed>').encode()
            def raise_for_status(self):
                pass
        with patch.object(publish.requests, 'get', return_value=Response()) as get:
            papers = publish.fetch_papers()
        self.assertIn('cat:astro-ph.SR', get.call_args_list[1].kwargs['params']['search_query'])
        self.assertIn('cat:hep-th', get.call_args_list[2].kwargs['params']['search_query'])
        self.assertEqual({p['title'] for p in papers},
                         {'White dwarf crystallization', 'Neutron star cooling', 'Black hole accretion', 'Boson star structure'})

    def test_optional_stellar_feed_failure_does_not_block_core_feed(self):
        class Response:
            status_code = 200
            content = ('<feed xmlns="http://www.w3.org/2005/Atom">' + ''.join(
                f'<entry><id>https://arxiv.org/abs/2612.0000{i}</id><title>{title}</title>'
                '<summary>A compact object</summary><published>2026-12-06T00:00:00Z</published></entry>'
                for i, title in enumerate(('Black hole merger', 'Neutron star cooling', 'Pulsar timing'))
            ) + '</feed>').encode()
            def raise_for_status(self):
                pass
        with patch.object(publish.requests, 'get', side_effect=[Response()] + [requests.Timeout('feed timed out')] * 6):
            papers = publish.fetch_papers()
        self.assertEqual(len(papers), 3)

    def test_explicit_theory_feed_is_optional_and_deduplicated(self):
        def feed(title, ident):
            class Response:
                status_code = 200
                content = (f'<feed xmlns="http://www.w3.org/2005/Atom"><entry>'
                           f'<id>https://arxiv.org/abs/{ident}</id><title>{title}</title>'
                           '<summary>Compact-object model</summary></entry></feed>').encode()
                def raise_for_status(self):
                    pass
            return Response()
        core = feed('Black hole merger', '2612.00001')
        # The core feed must still supply enough papers when the optional feeds are present.
        core.content = core.content.replace(b'</feed>',
            b'<entry><id>https://arxiv.org/abs/2612.00002</id><title>Neutron star timing</title>'
            b'<summary>Compact star</summary></entry><entry><id>https://arxiv.org/abs/2612.00003</id>'
            b'<title>Pulsar signal</title><summary>Compact star</summary></entry></feed>')
        with patch.object(publish.requests, 'get', side_effect=[core, feed('White dwarf cooling', '2612.00004'),
                                                               feed('Boson star oscillations', '2612.00005')]) as get:
            papers = publish.fetch_papers()
        self.assertIn('cat:hep-th', get.call_args.kwargs['params']['search_query'])
        self.assertIn('ti:"black hole"', get.call_args.kwargs['params']['search_query'])
        self.assertIn('ti:"quark star"', get.call_args.kwargs['params']['search_query'])
        self.assertEqual(get.call_args.kwargs['params']['max_results'], 120)
        self.assertEqual(len({p['id'] for p in papers}), 5)

    def test_extra_optional_visuals_are_trimmed_without_losing_profile(self):
        visual = {"type": "illustration", "prompt": "A compact star beside a disk",
                  "caption": "Conceptual view of the source geometry.",
                  "alt": "A compact star and its surrounding disk."}
        articles = [{"kind": kind, "visual": visual.copy()} for kind in
                    ("lead", "accessible", "analysis", "accessible", "people")]
        publish.limit_optional_visuals(articles)
        self.assertEqual([a["visual"] is not None for a in articles],
                         [True, True, False, False, False])

    def test_shortlist_keeps_distinct_beat_among_many_pulsar_papers(self):
        pulsars = [{"id": str(i), "title": f"Pulsar topic{chr(97 + i // 26)}{chr(97 + i % 26)}",
                    "abstract": "Telescope data from a pulsar timing survey"} for i in range(30)]
        other = {"id": "jet", "title": "Accretion jet geometry in M87",
                 "abstract": "An observation of the jet near a black hole"}
        shortlisted = publish.shortlist_papers(pulsars + [other], [])
        self.assertIn("jet", {paper["id"] for paper in shortlisted})
        self.assertLessEqual(len(shortlisted), 64)

    def test_recent_beats_uses_primary_papers_and_three_issues(self):
        issues = [{"papers": [{"title": "Pulsar timing"}]},
                  {"papers": [{"title": "Black hole accretion disk"}]},
                  {"papers": [{"title": "Neutron star merger"}]},
                  {"papers": [{"title": "Quantum black hole entropy"}]}]
        self.assertEqual(publish.recent_beats(issues),
                         ["pulsars and magnetars", "accretion and jets", "mergers and gravitational waves"])


if __name__ == "__main__":
    unittest.main()
