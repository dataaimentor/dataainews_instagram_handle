"""Gumroad caption line + post-publish comment (pin: no Graph API)."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.caption_generator import (FOLLOW_LINE, GUMROAD_LINE, GUMROAD_URL,
                                   build_carousel_caption)
from src.instagram_publisher import GUMROAD_COMMENT, publish


def stories_cards(n=8, title_len=60):
    stories, cards = [], []
    for i in range(n):
        stories.append({"title": (f"Story {i} " + "x" * title_len),
                        "source": "Example News", "link": f"https://e.co/{i}"})
        cards.append({"emoji": "🚀", "category": "MODEL",
                      "stats": [("42%", "growth")]})
    return stories, cards


class FakePublisher:
    def __init__(self, existing=(), fail_comment=False):
        self.existing = list(existing)
        self.fail_comment = fail_comment
        self.posted = []
        self.carousels = 0

    def publish_carousel(self, urls, caption):
        self.carousels += 1
        return "media123", "https://www.instagram.com/p/abc/"

    def list_comments(self, media_id):
        return self.existing

    def post_comment(self, media_id, message):
        if self.fail_comment:
            raise RuntimeError("(#200) permission instagram_manage_comments")
        self.posted.append((media_id, message))
        return "comment456"


class CaptionTests(unittest.TestCase):
    def test_gumroad_line_present_and_within_limit(self):
        stories, cards = stories_cards()
        caption = build_carousel_caption(stories, cards, "23 December 2026", "Hook.")
        self.assertIn(GUMROAD_LINE, caption)
        self.assertIn(GUMROAD_URL, caption)
        self.assertLessEqual(len(caption), 2200)

    def test_follow_dataaimentor_exactly_once(self):
        stories, cards = stories_cards()
        caption = build_carousel_caption(
            stories, cards, "23 December 2026",
            "Follow @dataaimentor for more! Great hook.")
        self.assertEqual(caption.lower().count("follow @dataaimentor"), 1)
        self.assertIn("Follow @dataaimentor for more!", caption)
        normal = build_carousel_caption(stories, cards, "23 December 2026", "Hook.")
        self.assertIn(FOLLOW_LINE, normal)
        self.assertIn("@dataaimentor on Instagram", normal)
        self.assertEqual(normal.lower().count("follow @dataaimentor"), 1)

    def test_gumroad_survives_long_titles(self):
        stories, cards = stories_cards(title_len=300)
        caption = build_carousel_caption(stories, cards, "23 December 2026", "H" * 300)
        self.assertIn(GUMROAD_LINE, caption)
        self.assertLessEqual(len(caption), 2200)


class CommentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = os.path.join(self.tmp.name, "publish_state.json")

    def tearDown(self):
        self.tmp.cleanup()

    def run_publish(self, pub):
        return publish("carousel", "2026-12-24", "caption",
                       image_urls=["https://x/1.jpg", "https://x/2.jpg"],
                       dry_run=False, auto_publish=True,
                       state_path=self.state, publisher=pub,
                       verifier=lambda u, session=None: True)

    def test_comment_posted_once_and_recorded(self):
        pub = FakePublisher()
        result = self.run_publish(pub)
        self.assertEqual(result["status"], "published")
        self.assertEqual(result["gumroad_comment_status"], "posted")
        self.assertEqual(result["gumroad_comment_id"], "comment456")
        self.assertFalse(result["gumroad_pinned"])  # no pin API
        self.assertEqual(pub.posted, [("media123", GUMROAD_COMMENT)])
        # Second call: already_published, no duplicate post/comment.
        again = self.run_publish(pub)
        self.assertEqual(again["status"], "already_published")
        self.assertEqual(pub.carousels, 1)
        self.assertEqual(len(pub.posted), 1)

    def test_existing_gumroad_comment_adopted_not_duplicated(self):
        pub = FakePublisher(existing=[{"id": "old1",
                                       "text": f"books {GUMROAD_URL}"}])
        result = self.run_publish(pub)
        self.assertEqual(result["gumroad_comment_status"], "adopted_existing")
        self.assertEqual(result["gumroad_comment_id"], "old1")
        self.assertEqual(pub.posted, [])

    def test_comment_failure_recorded_and_retried_without_republish(self):
        pub = FakePublisher(fail_comment=True)
        result = self.run_publish(pub)
        self.assertEqual(result["status"], "published")  # post stays live
        self.assertEqual(result["gumroad_comment_status"], "failed")
        pub.fail_comment = False
        retry = self.run_publish(pub)  # already_published path
        self.assertEqual(retry["status"], "already_published")
        self.assertEqual(retry["gumroad_comment_status"], "posted")
        self.assertEqual(pub.carousels, 1)  # never republished
        state = json.load(open(self.state))
        rec = state["published"]["2026-12-24:carousel"]
        self.assertEqual(rec["gumroad_comment_id"], "comment456")


if __name__ == "__main__":
    unittest.main()
