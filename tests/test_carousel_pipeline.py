import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image

from src.caption_generator import (build_carousel_caption, build_reel_caption,
                                   clean_text)
from src.carousel_pipeline import (filter_unused, generate_package, ist_today,
                                   load_history, record_used, save_history,
                                   story_sections, validate_package)
from src.instagram_publisher import (build_carousel_payloads,
                                     build_reel_payload, publish)
from src.news_fetcher import fetch_feed
from src.news_ranker import is_fresh, rank_items
from src.render_carousel import render_reel_cover

NOW = datetime(2026, 12, 18, 6, 30, tzinfo=timezone.utc)


def story(i, hours_ago=2, link=None):
    published = (NOW - timedelta(hours=hours_ago)).isoformat()
    return {
        "title": f"Databricks ships feature {i} for data engineering teams",
        "link": link or f"https://example.com/story-{i}",
        "summary": f"<p>Release {i} adds incremental processing &amp; "
                   f"lower latency for lakehouse pipelines.</p>",
        "published": published,
        "source": "Databricks Blog",
        "topics": ["data engineering"],
    }


class CaptionTests(unittest.TestCase):
    def test_carousel_caption_matches_existing_posts(self):
        from src.story_cards import story_card
        stories = [story(i) for i in range(1, 9)]
        cards = [story_card(s) for s in stories]
        caption = build_carousel_caption(stories, cards, "18 December 2026",
                                         "Hook line.")
        self.assertTrue(caption.startswith("🚀 Data AI News | 18 December 2026"))
        self.assertIn("Which story changes your STACK? Comment the slide number 👇",
                      caption)
        self.assertIn("Follow @dataaimentor for daily Data, AI, Cloud & "
                      "Agentic AI updates.", caption)
        self.assertNotIn("Comment BRIEF", caption)
        self.assertLessEqual(len(caption), 2200)

    def test_reel_caption(self):
        caption = build_reel_caption(story(1), "18 December 2026")
        self.assertIn("Comment BRIEF", caption.splitlines()[0])
        self.assertIn("https://example.com/story-1", caption)
        self.assertNotIn("@dataaimentor", caption)
        self.assertLessEqual(len(caption), 2200)

    def test_clean_text_strips_html(self):
        self.assertEqual(clean_text("<p>A &amp; B</p>  C"), "A & B C")

    def test_sections_derive_from_source_only(self):
        sections = story_sections(story(1))
        self.assertTrue(sections["what"])
        self.assertNotIn("<p>", sections["what"])


class FreshnessDedupeTests(unittest.TestCase):
    def test_stale_story_excluded_unknown_date_kept(self):
        stale = story(1, hours_ago=100)
        unknown = story(2)
        unknown["published"] = ""
        fresh = story(3, hours_ago=1)
        self.assertFalse(is_fresh(stale, now=NOW))
        self.assertTrue(is_fresh(unknown, now=NOW))
        ranked = rank_items([stale, unknown, fresh], limit=5, now=NOW,
                            keywords=["databricks"])
        links = [s["link"] for s in ranked]
        self.assertNotIn(stale["link"], links)
        self.assertEqual(links[0], fresh["link"])  # fresh beats unknown-date

    def test_ranker_dedupes_and_excludes_history(self):
        a = story(1, link="https://example.com/a?utm_source=x")
        b = story(2, link="https://example.com/a")
        c = story(3, link="https://example.com/c")
        ranked = rank_items([a, b, c], limit=5, now=NOW,
                            exclude_links=["https://example.com/c"],
                            keywords=[])
        self.assertEqual(len(ranked), 1)

    def test_history_roundtrip_and_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "history.json")
            history = load_history(path)
            record_used(history, [story(1)], "2026-12-18", kind="carousel")
            save_history(history, path)
            loaded = load_history(path)
            remaining = filter_unused([story(1), story(2)], loaded)
            self.assertEqual([s["link"] for s in remaining],
                             ["https://example.com/story-2"])

    def test_ist_today(self):
        # 20:00 UTC = 01:30 IST next day
        self.assertEqual(
            ist_today(datetime(2026, 12, 18, 20, 0, tzinfo=timezone.utc)),
            "2026-12-19")


class FetcherTests(unittest.TestCase):
    def test_dead_feed_fails_gracefully(self):
        class Boom:
            def get(self, *a, **k):
                raise ConnectionError("down")
        items = fetch_feed({"name": "Dead", "url": "https://x.invalid/feed"},
                           session=Boom())
        self.assertEqual(items, [])


class PackageTests(unittest.TestCase):
    def test_package_layout_eight_stories_ten_slides(self):
        with tempfile.TemporaryDirectory() as tmp:
            stories = [story(i) for i in range(1, 10)]  # 9 in, exactly 8 used
            package_dir, manifest = generate_package(
                stories, out_root=tmp, date_str="2026-12-18")
            self.assertEqual(len(manifest["stories"]), 8)
            self.assertEqual(manifest["slide_count"], 10)  # cover+8+cta
            self.assertEqual(validate_package(package_dir), [])
            for name in manifest["slides"]:
                with Image.open(os.path.join(package_dir, name)) as im:
                    self.assertEqual(im.size, (2160, 2700))
                    self.assertEqual(im.format, "JPEG")
            caption = open(os.path.join(package_dir, "caption.txt"),
                           encoding="utf-8").read()
            self.assertTrue(caption.startswith("🚀 Data AI News |"))
            metadata = json.load(open(os.path.join(package_dir, "metadata.json"),
                                      encoding="utf-8"))
            self.assertEqual(metadata["stories"][0]["sources"][0],
                             "https://example.com/story-1")

    def test_fewer_than_eight_stories_refuses_never_padded(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                generate_package([story(1), story(2)], out_root=tmp,
                                 date_str="2026-12-18")

    def test_no_stories_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                generate_package([], out_root=tmp, date_str="2026-12-18")

    def test_reel_cover_dimensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "cover.jpg")
            render_reel_cover(story(1), path)
            with Image.open(path) as im:
                self.assertEqual(im.size, (1080, 1920))


class PublishTests(unittest.TestCase):
    def test_payload_construction(self):
        plan = build_carousel_payloads(
            ["https://x/1.jpg", "https://x/2.jpg"], "caption")
        self.assertEqual(len(plan["children"]), 2)
        self.assertEqual(plan["parent"]["media_type"], "CAROUSEL")
        reel = build_reel_payload("https://x/v.mp4", "cap", "https://x/c.jpg")
        self.assertEqual(reel["container"]["media_type"], "REELS")
        self.assertEqual(reel["container"]["cover_url"], "https://x/c.jpg")

    def test_dry_run_posts_nothing_and_gate_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = os.path.join(tmp, "publish_state.json")
            result = publish(
                kind="carousel", date_str="2026-12-18", caption="cap",
                image_urls=["https://x/1.jpg", "https://x/2.jpg"],
                dry_run=False, auto_publish=False, state_path=state,
                verifier=lambda url, session=None: True)
            self.assertEqual(result["status"], "dry_run")
            self.assertFalse(os.path.exists(state))

    def test_unverified_media_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = publish(
                kind="carousel", date_str="2026-12-18", caption="cap",
                image_urls=["https://x/1.jpg", "https://x/2.jpg"],
                dry_run=True, auto_publish=True,
                state_path=os.path.join(tmp, "publish_state.json"),
                verifier=lambda url, session=None: False)
        self.assertEqual(result["status"], "media_url_unverified")

    def test_idempotent_second_publish_skips(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = os.path.join(tmp, "publish_state.json")
            calls = []

            class FakePublisher:
                def publish_carousel(self, urls, caption):
                    calls.append(urls)
                    return "123", "https://www.instagram.com/p/abc/"

            kwargs = dict(kind="carousel", date_str="2026-12-18", caption="cap",
                          image_urls=["https://x/1.jpg", "https://x/2.jpg"],
                          dry_run=False, auto_publish=True, state_path=state,
                          publisher=FakePublisher(),
                          verifier=lambda url, session=None: True)
            first = publish(**kwargs)
            second = publish(**kwargs)
            self.assertEqual(first["status"], "published")
            self.assertEqual(first["permalink"],
                             "https://www.instagram.com/p/abc/")
            self.assertEqual(second["status"], "already_published")
            self.assertEqual(len(calls), 1)
            saved = json.load(open(state, encoding="utf-8"))
            self.assertIn("2026-12-18:carousel", saved["published"])


if __name__ == "__main__":
    unittest.main()
