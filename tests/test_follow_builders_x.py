"""Tests for follow_builders_x module."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from lib import follow_builders_x


class TestConfig(unittest.TestCase):
    def test_disabled_by_default(self):
        self.assertFalse(follow_builders_x.is_enabled({}))

    def test_enabled_with_truthy_flag(self):
        self.assertTrue(follow_builders_x.is_enabled({"FOLLOW_BUILDERS_ENABLE": "true"}))

    def test_custom_feed_url(self):
        cfg = {"FOLLOW_BUILDERS_FEED_URL": "https://example.com/feed.json"}
        self.assertEqual(follow_builders_x.get_feed_url(cfg), "https://example.com/feed.json")


class TestSearchX(unittest.TestCase):
    @patch("lib.follow_builders_x.http.get")
    def test_filters_feed_by_topic_and_date(self, mock_get):
        mock_get.return_value = {
            "generatedAt": "2026-03-30T07:24:33.675Z",
            "lookbackHours": 24,
            "x": [
                {
                    "name": "Peter Steinberger",
                    "handle": "steipete",
                    "bio": "OpenClaw",
                    "tweets": [
                        {
                            "id": "1",
                            "text": "openclaw is dead",
                            "createdAt": "2026-03-29T23:52:01.000Z",
                            "url": "https://x.com/steipete/status/1",
                            "likes": 651,
                            "retweets": 74,
                            "replies": 39,
                        },
                        {
                            "id": "2",
                            "text": "pizza night",
                            "createdAt": "2026-03-29T21:00:00.000Z",
                            "url": "https://x.com/steipete/status/2",
                            "likes": 1,
                            "retweets": 0,
                            "replies": 0,
                        },
                    ],
                },
            ],
        }

        result = follow_builders_x.search_x(
            "openclaw",
            "2026-02-28",
            "2026-03-30",
            depth="default",
            config={"FOLLOW_BUILDERS_ENABLE": "true"},
        )

        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["author_handle"], "steipete")
        self.assertIn("follow-builders", result["items"][0]["why_relevant"])

    @patch("lib.follow_builders_x.http.get")
    def test_invalid_feed_returns_error(self, mock_get):
        mock_get.return_value = {"generatedAt": "2026-03-30T07:24:33.675Z"}

        result = follow_builders_x.search_x(
            "openclaw",
            "2026-02-28",
            "2026-03-30",
            config={"FOLLOW_BUILDERS_ENABLE": "true"},
        )

        self.assertEqual(result["items"], [])
        self.assertIn("Invalid follow-builders feed", result["error"])


if __name__ == "__main__":
    unittest.main()
