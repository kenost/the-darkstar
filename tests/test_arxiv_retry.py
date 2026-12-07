import unittest
from unittest.mock import patch
import requests
import publish


def response(status, retry_after=None):
    result = requests.Response()
    result.status_code = status
    result.url = "https://export.arxiv.org/api/query"
    if retry_after is not None:
        result.headers["Retry-After"] = retry_after
    return result


class ArxivRetryTests(unittest.TestCase):
    def setUp(self):
        publish._last_arxiv_api_request = None

    def test_rate_limit_retries_and_respects_retry_after(self):
        with (patch.object(publish.requests, "get", side_effect=[response(429, "90"), response(200)]) as get,
              patch.object(publish.time, "sleep") as sleep):
            self.assertEqual(publish.arxiv_api_get({}, 10).status_code, 200)
        self.assertEqual(get.call_count, 2)
        self.assertIn(90.0, [call.args[0] for call in sleep.call_args_list])

    def test_retry_limit_and_nontransient_error(self):
        with (patch.object(publish.requests, "get", side_effect=[response(429)] * 3) as get,
              patch.object(publish.time, "sleep")):
            with self.assertRaises(requests.HTTPError):
                publish.arxiv_api_get({}, 10)
        self.assertEqual(get.call_count, 3)
        publish._last_arxiv_api_request = None
        with (patch.object(publish.requests, "get", return_value=response(403)) as get,
              patch.object(publish.time, "sleep")):
            with self.assertRaises(requests.HTTPError):
                publish.arxiv_api_get({}, 10)
        self.assertEqual(get.call_count, 1)

    def test_long_retry_after_fails_without_early_retry(self):
        with (patch.object(publish.requests, "get", return_value=response(429, "3600")) as get,
              patch.object(publish.time, "sleep") as sleep):
            with self.assertRaises(requests.HTTPError):
                publish.arxiv_api_get({}, 10)
        self.assertEqual(get.call_count, 1)
        sleep.assert_not_called()

    def test_pacing_between_successful_calls(self):
        with (patch.object(publish.requests, "get", return_value=response(200)),
              patch.object(publish.time, "monotonic", side_effect=[10, 11, 14]),
              patch.object(publish.time, "sleep") as sleep):
            publish.arxiv_api_get({}, 10)
            publish.arxiv_api_get({}, 10)
        sleep.assert_called_once_with(2.0)
