import unittest

import publish


class EditorialDiversityTests(unittest.TestCase):
    def test_shortlist_keeps_distinct_beat_among_many_pulsar_papers(self):
        pulsars = [{"id": str(i), "title": f"Pulsar topic{chr(97 + i // 26)}{chr(97 + i % 26)}",
                    "abstract": "Telescope data from a pulsar timing survey"} for i in range(30)]
        other = {"id": "jet", "title": "Accretion jet geometry in M87",
                 "abstract": "An observation of the jet near a black hole"}
        shortlisted = publish.shortlist_papers(pulsars + [other], [])
        self.assertIn("jet", {paper["id"] for paper in shortlisted})
        self.assertLessEqual(len(shortlisted), 24)

    def test_recent_beats_uses_primary_papers_and_three_issues(self):
        issues = [{"papers": [{"title": "Pulsar timing"}]},
                  {"papers": [{"title": "Black hole accretion disk"}]},
                  {"papers": [{"title": "Neutron star merger"}]},
                  {"papers": [{"title": "Quantum black hole entropy"}]}]
        self.assertEqual(publish.recent_beats(issues),
                         ["pulsars and magnetars", "accretion and jets", "mergers and gravitational waves"])


if __name__ == "__main__":
    unittest.main()
