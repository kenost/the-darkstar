import unittest
from unittest.mock import patch

import publish


class ReviewRepairTests(unittest.TestCase):
    def test_auditor_revision_request_is_passed_without_publishing_unchecked_copy(self):
        with patch.object(publish, "gateway_text", return_value=(
                '{"revision_requests":["Correct the claimed signal using the supplied paper"]}')):
            with self.assertRaisesRegex(publish.ReviewNeedsRevision, "Correct the claimed signal"):
                publish.audit_articles([{"kind": "lead", "title": "Draft", "deck": "Deck", "body": "Body",
                                         "source_ids": ["1234.5678"], "supporting_source_ids": [],
                                         "visual": None, "equations": []}],
                                       [{"id": "1234.5678", "title": "Paper", "abstract": "Source"}], "Caption")

    def test_reviewer_feedback_goes_to_writer_and_revised_copy_is_reaudited(self):
        first = [{"title": "First draft"}]
        second = [{"title": "Revised draft"}]
        with (patch.object(publish, "draft_articles", side_effect=[
                (first, "cover scene", "caption"), (second, "cover scene", "caption")]) as writer,
              patch.object(publish, "audit_articles", side_effect=[
                  publish.ReviewNeedsRevision("Explain the measured signal using paper 1234.5678"),
                  (second, "corrected caption")]) as reviewer):
            result = publish.draft_and_review([{"id": "1234.5678"}], [], False)
        self.assertEqual(result, (second, "cover scene", "corrected caption"))
        self.assertIn("measured signal", writer.call_args_list[1].args[4])
        self.assertIs(writer.call_args_list[1].args[3], first)
        self.assertEqual(reviewer.call_count, 2)

    def test_malformed_review_gets_one_review_retry_without_redraft(self):
        draft = [{"title": "Valid draft"}]
        with (patch.object(publish, "draft_articles", return_value=(draft, "cover", "caption")) as writer,
              patch.object(publish, "audit_articles", side_effect=[
                  ValueError("Wrong citation order"), (draft, "caption")]) as reviewer):
            publish.draft_and_review([{"id": "1234.5678"}], [], False)
        self.assertEqual(writer.call_count, 1)
        self.assertEqual(reviewer.call_args_list[1].kwargs["retry_hint"], "Wrong citation order")


if __name__ == "__main__":
    unittest.main()
