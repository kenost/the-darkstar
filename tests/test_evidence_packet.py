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
        self.assertLess(len(packet), 15500)


if __name__ == "__main__":
    unittest.main()
