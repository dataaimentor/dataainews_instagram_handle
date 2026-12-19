import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.caption_generator import _hashtags
from src.carousel_pipeline import (filter_unused, record_used,
                                   select_fresh_stories)
from src.render_carousel import _stat_font, story_html, truncate_words
from src.story_cards import story_card

NOW = datetime(2026, 12, 19, 4, 0, tzinfo=timezone.utc)


def _items(n, age_hours=5, source_prefix="Src"):
    return [{
        "title": f"Story number {i} about agents",
        "link": f"https://example.com/story-{i}",
        "summary": "Agents and models and data pipelines in production.",
        "published": (NOW - timedelta(hours=age_hours)).isoformat(),
        "source": f"{source_prefix}{i % 6}",
    } for i in range(n)]


class FitTests(unittest.TestCase):
    def test_truncate_at_word_boundary(self):
        out = truncate_words("The Databricks Decisions API is generally available", 20)
        self.assertTrue(out.endswith("…"))
        self.assertNotIn("Decisio…", out)
        self.assertLessEqual(len(out), 21)

    def test_long_stat_gets_smaller_font(self):
        self.assertGreater(_stat_font("28x"), _stat_font("Amazon SageMaker AI"))
        self.assertGreaterEqual(_stat_font("Measuring human oversight"), 52)

    def test_story_html_has_fit_and_no_absolute_why_bar(self):
        card = story_card({
            "title": "The Databricks Decisions API is now generally available",
            "summary": ("Intelligence is eating software. Every day, we see "
                        "developers migrate hard-coded decisions to models "
                        "that learn from production data at scale."),
            "source": "Databricks Blog", "link": "https://example.com/x",
            "published": "2026-12-18"})
        html = story_html(card, 2, "19 Dec 2026")
        self.assertIn("class='fit'", html)
        self.assertIn("data-truncate='1'", html)
        self.assertIn("dataset.overflow", html)  # QA loop marker script
        # Why bar is in flow (flex column), never absolutely overlapped.
        self.assertNotIn("bottom:230px", html)
        self.assertIn("flex-direction:column", html)
        for big, _ in card["stats"]:
            self.assertLessEqual(len(big), 19, big)
        for _, _, text in card["details"]:
            self.assertLessEqual(len(text), 133, text)

    def test_hashtags_no_junk(self):
        stories = [{"title": "The Databricks Decisions API"},
                   {"title": "Set numeric targets in Amazon SageMaker"},
                   {"title": "From better models to faster inference with Etched"}]
        cards = [{"category": "DATA"}, {"category": "AI NEWS"},
                 {"category": "MODEL"}]
        tags = _hashtags(stories, cards)
        for junk in ("#The", "#Set", "#From"):
            self.assertNotIn(junk, tags)
        self.assertIn("#Databricks", tags)
        self.assertIn("#Etched", tags)


class FreshnessTests(unittest.TestCase):
    def test_same_day_retrigger_gets_fresh_stories(self):
        items = _items(24)
        history = {"used_links": [], "used_titles": [], "packages": []}
        first, info1 = select_fresh_stories(items, history, now=NOW,
                                           keywords=[])
        self.assertEqual(len(first), 8)
        record_used(history, first, "2026-12-19", "carousel")
        second, info2 = select_fresh_stories(items, history, now=NOW,
                                             keywords=[])
        self.assertEqual(len(second), 8)
        self.assertFalse({s["link"] for s in first}
                         & {s["link"] for s in second})
        self.assertEqual(info2["reused"], [])
        record_used(history, second, "2026-12-19", "carousel")
        third, _ = select_fresh_stories(items, history, now=NOW, keywords=[])
        self.assertFalse({s["link"] for s in first + second}
                         & {s["link"] for s in third})

    def test_existing_package_links_excluded(self):
        items = _items(16)
        history = {"used_links": [], "used_titles": [], "packages": []}
        stories, _ = select_fresh_stories(
            items, history, extra_links=[i["link"] for i in items[:8]],
            now=NOW, keywords=[])
        self.assertFalse({s["link"] for s in stories}
                         & {i["link"] for i in items[:8]})

    def test_window_expands_before_reuse(self):
        fresh = _items(4, age_hours=5)
        older = _items(8, age_hours=24 * 4, source_prefix="Old")
        for i, item in enumerate(older):
            item["link"] = f"https://example.com/old-{i}"
            item["title"] = f"Older story {i} about models"
        history = {"used_links": [], "used_titles": [], "packages": []}
        stories, info = select_fresh_stories(fresh + older, history,
                                             now=NOW, keywords=[])
        self.assertEqual(len(stories), 8)
        self.assertEqual(info["reused"], [])
        self.assertGreater(info["window_hours"], 72)

    def test_last_resort_reuses_oldest_with_log(self):
        items = _items(8)
        history = {"used_links": [], "used_titles": [], "packages": []}
        first, _ = select_fresh_stories(items, history, now=NOW, keywords=[])
        record_used(history, first, "2026-12-18", "carousel")
        stories, info = select_fresh_stories(items, history, now=NOW,
                                             keywords=[])
        self.assertEqual(len(stories), 8)
        self.assertEqual(len(info["reused"]), 8)

    def test_filter_unused_title_dedupe(self):
        history = {"used_links": [], "used_titles": ["Story number 1 about agents"],
                   "packages": []}
        out = filter_unused(_items(4), history)
        self.assertNotIn("https://example.com/story-1",
                         [s["link"] for s in out])


if __name__ == "__main__":
    unittest.main()


class WideningLoopTests(unittest.TestCase):
    def test_six_in_72h_widens_to_96h_and_succeeds(self):
        # Reproduces run 50416064910: only 6 fresh unused in 72h.
        fresh = _items(6, age_hours=10)
        slightly_older = _items(6, age_hours=90, source_prefix="Wide")
        for i, item in enumerate(slightly_older):
            item["link"] = f"https://example.com/wide-{i}"
            item["title"] = f"Widened story {i} about data"
        history = {"used_links": [], "used_titles": [], "packages": []}
        stories, info = select_fresh_stories(fresh + slightly_older, history,
                                             now=NOW, keywords=[])
        self.assertEqual(len(stories), 8)
        self.assertEqual(info["window_hours"], 96)
        self.assertEqual(info["reused"], [])

    def test_feed_retry_recovers_transient_failure(self):
        from src.news_fetcher import fetch_feed
        xml = (b'<?xml version="1.0"?><rss version="2.0"><channel>'
               b'<title>T</title><item><title>Agent story</title>'
               b'<link>https://example.com/a</link>'
               b'<description>Summary</description></item>'
               b'</channel></rss>')

        class Resp:
            content = xml

            def raise_for_status(self):
                pass

        class Flaky:
            calls = 0

            def get(self, url, timeout=None, headers=None):
                Flaky.calls += 1
                if Flaky.calls < 3:
                    raise ConnectionError("TLS handshake failed")
                return Resp()

        items = fetch_feed({"name": "Flaky", "url": "https://example.com/feed"},
                           session=Flaky())
        self.assertEqual(Flaky.calls, 3)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "Agent story")
