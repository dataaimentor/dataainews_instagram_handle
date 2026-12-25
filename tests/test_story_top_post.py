import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PIL import Image

from src.story_top_post import (SLOTS, build_story_payload, guard_key,
                                hook_from_caption, pick_top, publish_story,
                                render_story, score_media)

NOW = datetime(2026, 12, 26, 7, 0, tzinfo=timezone.utc)


def media(mid, days_ago=1, likes=0, comments=0, caption="Hook line here"):
    return {
        "id": mid, "caption": caption, "media_type": "CAROUSEL_ALBUM",
        "media_product_type": "FEED", "media_url": f"https://x/{mid}.jpg",
        "thumbnail_url": f"https://x/{mid}.jpg",
        "permalink": f"https://www.instagram.com/p/{mid}/",
        "timestamp": (NOW - timedelta(days=days_ago)).isoformat(),
        "like_count": likes, "comments_count": comments,
    }


def state_with(*source_ids, days_ago=0):
    return {"published": {
        f"2026-12-26:story-top:1230{i}": {
            "kind": "story-top", "source_media_id": src,
            "published_at": (NOW - timedelta(days=days_ago)).isoformat(),
        } for i, src in enumerate(source_ids)}}


class ScoringTest(unittest.TestCase):
    def test_insights_weighting(self):
        post = media("a", likes=10, comments=2)
        self.assertEqual(
            score_media(post, {"views": 100, "saved": 4, "shares": 2}),
            100 + 100 + 60 + 30 + 20)

    def test_fallback_likes_comments(self):
        self.assertEqual(score_media(media("a", likes=10, comments=2), {}),
                         50)

    def test_saves_shares_beat_raw_views(self):
        viral = media("viral")
        saved = media("saved")
        picked, _, _ = pick_top(
            [viral, saved],
            {"viral": {"views": 500}, "saved": {"views": 100, "saved": 20}},
            {"published": {}}, "1230", NOW)
        self.assertEqual(picked["id"], "saved")


class PickTest(unittest.TestCase):
    def test_no_repeat_same_day_or_7d(self):
        posts = [media("top", likes=100), media("next", likes=50)]
        picked, _, window = pick_top(posts, {}, state_with("top"),
                                     "1730", NOW)
        self.assertEqual((picked["id"], window), ("next", 7))

    def test_slots_2_3_skip_without_distinct(self):
        picked, _, _ = pick_top([media("only", likes=9)], {},
                                state_with("only"), "2030", NOW)
        self.assertIsNone(picked)

    def test_first_slot_widens_window(self):
        old = media("old", days_ago=20, likes=5)
        picked, _, window = pick_top([old], {}, {"published": {}},
                                     "1230", NOW)
        self.assertEqual((picked["id"], window), ("old", 30))

    def test_first_slot_repeat_oldest_only_option(self):
        only = media("only", days_ago=40, likes=5)
        picked, _, window = pick_top([only], {}, state_with("only"),
                                     "1230", NOW)
        self.assertEqual((picked["id"], window), ("only", "repeat-oldest"))

    def test_story_media_excluded(self):
        story = media("s", likes=999)
        story["media_product_type"] = "STORY"
        picked, _, _ = pick_top([story, media("post", likes=1)], {},
                                {"published": {}}, "1230", NOW)
        self.assertEqual(picked["id"], "post")


class GuardRenderPublishTest(unittest.TestCase):
    def test_guard_keys_and_crons(self):
        self.assertEqual(guard_key("2026-12-26", "1230"),
                         "2026-12-26:story-top:1230")
        self.assertEqual(guard_key("2026-12-26", "1730"),
                         "2026-12-26:story-top:1730")
        self.assertEqual(guard_key("2026-12-26", "2030"),
                         "2026-12-26:story-top:2030")
        self.assertEqual([SLOTS[s][1] for s in ("1230", "1730", "2030")],
                         ["0 7 * * *", "0 12 * * *", "0 15 * * *"])
        with self.assertRaises(ValueError):
            guard_key("2026-12-26", "0900")

    def test_hook(self):
        self.assertEqual(
            hook_from_caption("🚀 Big AI move today #ai\nbody"),
            "Big AI move today")
        self.assertEqual(hook_from_caption(""), "Today's top Data + AI post")

    def test_render_spec(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "story-1230.jpg")
            render_story(Image.new("RGB", (1080, 1350), (200, 180, 255)),
                         "A strong hook for the story", out)
            with Image.open(out) as img:
                self.assertEqual(img.size, (1080, 1920))
                self.assertEqual(img.format, "JPEG")

    def test_story_payload_and_publish_flow(self):
        self.assertEqual(build_story_payload("https://x/s.jpg"),
                         {"media_type": "STORIES",
                          "image_url": "https://x/s.jpg"})
        calls = []

        class Resp:
            status_code = 200
            text = "{}"

            def __init__(self, payload):
                self._payload = payload

            def json(self):
                return self._payload

        class Session:
            def post(self, url, data=None, timeout=None):
                calls.append(("POST", url, data))
                if url.endswith("/media_publish"):
                    return Resp({"id": "story-media-1"})
                return Resp({"id": "container-1"})

            def get(self, url, params=None, timeout=None):
                calls.append(("GET", url, params))
                return Resp({"status_code": "FINISHED"})

        media_id = publish_story("ig1", "secret-token", "https://x/s.jpg",
                                 session=Session(), sleep=lambda _: None)
        self.assertEqual(media_id, "story-media-1")
        container = calls[0][2]
        self.assertEqual(container["media_type"], "STORIES")
        self.assertEqual(container["image_url"], "https://x/s.jpg")


if __name__ == "__main__":
    unittest.main()
