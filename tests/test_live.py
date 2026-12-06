"""Live tests — hit the real augsburger-allgemeine.de RSS feed
and article pages. Cautious: few requests.

Run:  pytest tests/test_live.py -v
Skip: pytest -m "not live"  (or set AA_SKIP_LIVE=1)
"""
import json
import os
import pathlib
import sys
import unittest

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from augsburger_allgemeine_mcp import server as srv

pytestmark = pytest.mark.live
SKIP = os.environ.get("AA_SKIP_LIVE") == "1"


@pytest.mark.skipif(SKIP, reason="AA_SKIP_LIVE=1")
class TestLive(unittest.TestCase):
    def test_latest_live(self):
        out = json.loads(srv.aa_latest(limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        self.assertTrue(all(i["title"] and i["link"] for i in out["items"]))
        self.assertTrue(all(
            i["link"].startswith("https://www.augsburger-allgemeine.de/")
            for i in out["items"]
        ))
        # Descriptions are never empty; nearly every item
        # carries an image (1 of 72 sampled had none).
        self.assertTrue(all(i["description"] for i in out["items"]))
        print(f"\nLIVE latest: {out['count']} items, first: {out['items'][0]['title']}")

    def test_by_topic_live(self):
        for topic in ("Bayern", "Politik", "Augsburg"):
            out = json.loads(srv.aa_by_topic(topic, limit=3))
            self.assertNotIn("error", out)
            self.assertGreaterEqual(out["count"], 1)
            self.assertTrue(all(
                i["topic"].casefold() == topic.casefold()
                for i in out["items"]
            ))
            print(f"\nLIVE topic {topic}: {out['count']} items")

    def test_by_topic_invalid_live(self):
        out = json.loads(srv.aa_by_topic("Hamburg", limit=3))
        self.assertIn("error", out)
        self.assertIn("available_topics", out)

    def test_topics_live(self):
        out = json.loads(srv.aa_topics())
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 20)
        print(f"\nLIVE topics: {out['count']} topics")

    def test_search_live(self):
        out = json.loads(srv.aa_search_news("Augsburg", limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        print(f"\nLIVE search 'Augsburg': {out['total_results']} hits")

    def test_videos_live(self):
        out = json.loads(srv.aa_videos(limit=5))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        self.assertTrue(all(i["kind"] == "video" for i in out["items"]))
        print(f"\nLIVE videos: {out['count']} items")

    def test_get_article_live(self):
        latest = json.loads(srv.aa_latest(limit=5))
        self.assertNotIn("error", latest)
        # Take the first non-video item (video pages have no body).
        url = next(
            i["link"] for i in latest["items"] if i["kind"] == "article"
        )
        out = json.loads(srv.aa_get_article(url))
        self.assertNotIn("error", out)
        self.assertTrue(out["title"])
        self.assertGreaterEqual(out["word_count"], 1)
        self.assertFalse(out["paywalled"])
        print(f"\nLIVE article: {out['title'][:80]} ({out['word_count']} words, kind={out['kind']})")

    def test_get_video_live(self):
        videos = json.loads(srv.aa_videos(limit=1))
        self.assertNotIn("error", videos)
        self.assertGreaterEqual(videos["count"], 1)
        out = json.loads(srv.aa_get_article(videos["items"][0]["link"]))
        self.assertNotIn("error", out)
        self.assertEqual(out["kind"], "video")
        self.assertTrue(out["description"])
        print(f"\nLIVE video: {out['title'][:80]} (duration={out['duration']})")

    def test_health_live(self):
        out = json.loads(srv.aa_health())
        self.assertEqual(out["status"], "ok")
        print(f"\nLIVE health: {out}")
