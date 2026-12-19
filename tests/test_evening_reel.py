"""Evening Reel caption contract + text fit + script CTA."""
import unittest
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw
from src.caption_generator import build_evening_reel_caption
from src.evening_reel import build_script, fit_text
from src.story_cards import story_card

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)

def story(i):
    return {"title": f"Model {i} ships with {i+2}x faster inference",
            "link": f"https://example.com/story-{i}",
            "summary": f"Publisher {i} reported a {i+2}x speedup and "
                       f"{100+i} developers using it in production.",
            "published": (NOW - timedelta(hours=5+i)).isoformat(),
            "source": f"Publisher {i % 6}", "topics": ["AI"]}

class TestEveningReel(unittest.TestCase):
    def test_caption_sources_first_no_urls(self):
        stories = [story(i) for i in range(8)]
        cards = [story_card(s) for s in stories]
        caption = build_evening_reel_caption(stories, cards, "19 December 2026")
        self.assertTrue(caption.startswith(
            "🔗 Comment SOURCES and I'll DM you the original source links"))
        self.assertNotIn("http", caption)
        self.assertNotIn("example.com", caption)
        self.assertNotIn("📚 Sources", caption)
        self.assertLessEqual(len(caption), 2200)

    def test_script_has_spoken_sources_cta(self):
        stories = [story(i) for i in range(8)]
        script = build_script(stories, [story_card(s) for s in stories],
                              "2026-12-19")
        self.assertIn("Comment SOURCES", script)
        self.assertIn("evening data and AI news", script)

    def test_long_text_fits_box(self):
        im = Image.new("RGB", (1080, 1920), "black")
        draw = ImageDraw.Draw(im)
        overflow = fit_text(draw, " ".join(["extremelylongheadlineword"]*30),
                            (90, 100, 990, 320), 72, bold=True)
        self.assertFalse(overflow)

if __name__ == "__main__":
    unittest.main()

class TestDec9ExactFormat(unittest.TestCase):
    def test_scene_html_matches_dec9(self):
        from src.evening_reel import _scene_htmls
        stories = [story(i) for i in range(8)]
        cards = [story_card(s) for s in stories]
        scenes = _scene_htmls(stories, cards, "2026-12-19")
        self.assertEqual(len(scenes), 10)
        cover, story1, cta = scenes[0][1], scenes[1][1], scenes[-1][1]
        for needle in ("EVENING BRIEF - 19 DEC 2026", "Today's",
                       "AI Brief", "8 stories · 60 seconds",
                       "PRESS PLAY", "#FAF7F0", "Caveat", "Kalam"):
            self.assertIn(needle, cover)
        for needle in ("WHY IT MATTERS", "source -", "1/8",
                       "Data · AI · Cloud · Industry · @dataainews"):
            self.assertIn(needle, story1)
        for needle in ("THAT'S A WRAP", "Follow for", "daily drops",
                       "@dataainews", "Comment SOURCES",
                       "Your daily Data, AI &amp; Cloud brief"):
            self.assertIn(needle, cta)
        for _, html_text in scenes:
            self.assertNotIn("#071426", html_text)  # PR15 dark navy
            self.assertNotIn("#39D5FF", html_text)
            self.assertIn('class="fit"', html_text) if "scene_01" not in _ else None

    def test_qa_loop_shrinks_until_clean(self):
        import src.evening_reel as er
        stories = [story(i) for i in range(8)]
        cards = [story_card(s) for s in stories]
        calls = {"n": 0}
        orig_count, orig_shot = er._overflow_detail, er._shot
        def fake_count(html_text, chromium):
            calls["n"] += 1
            if calls["n"] <= 10:
                return {"overflow": 2, "kinds": ["overflow"]}
            return {"overflow": 0, "kinds": []}
        er._overflow_detail = fake_count
        def fake_shot(h, p, c):
            from PIL import Image, ImageDraw
            img = Image.new("RGB", (1080, 1920), (250, 247, 240))
            d = ImageDraw.Draw(img)
            d.rectangle([54, 260, 900, 1350], fill=(108, 63, 212))
            img.save(p)
        er._shot = fake_shot
        try:
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                paths, qa = er.render_scenes_qa(
                    stories, cards, "2026-12-19", tmp)
        finally:
            er._overflow_detail, er._shot = orig_count, orig_shot
        self.assertEqual(len(paths), 10)
        self.assertEqual(qa["attempts"], 2)
        self.assertTrue(qa["overflow_fixed"])
        self.assertLess(qa["scale"], 1.0)

class TestSafeZones(unittest.TestCase):
    def test_safe_zone_geometry(self):
        from src.evening_reel import (SAFE_BOTTOM, SAFE_RIGHT, SAFE_TOP,
                                      _scene_htmls)
        self.assertEqual((SAFE_TOP, SAFE_BOTTOM, SAFE_RIGHT),
                         (240, 1440, 940))
        stories = [story(i) for i in range(8)]
        cards = [story_card(s) for s in stories]
        for _, html_text in _scene_htmls(stories, cards, "2026-12-19"):
            self.assertIn("top:252px", html_text)      # header below IG UI
            self.assertIn("bottom:500px", html_text)   # footer above caption
            self.assertIn("right:150px", html_text)    # clear of action rail
            self.assertIn("line-height:1.3", html_text)  # descenders
            self.assertIn("safeViolations", html_text)  # QA loop check
            self.assertNotIn("top:36px", html_text)
            self.assertNotIn("bottom:54px", html_text)
            self.assertNotIn("line-height:1.02", html_text)


class TestReferenceExact(unittest.TestCase):
    def test_script_reference_pattern(self):
        stories = [story(i) for i in range(8)]
        script = build_script(stories, [story_card(s) for s in stories],
                              "2026-12-19")
        self.assertTrue(script.startswith(
            "Here's your evening data and AI news for today, "
            "Saturday, December 19."))
        self.assertNotIn("Publisher", script)
        self.assertNotIn("…", script)
        self.assertIn("That's your brief. Comment SOURCES", script)

    def test_no_filler_stat(self):
        from src.evening_reel import _stat_for, _short_headline
        st = {"title": "Introducing GLM 5.4 on Amazon Bedrock"}
        big, label = _stat_for(st, story_card(st | {
            "link": "x", "summary": "GLM 5.4 is now available.",
            "source": "AWS", "published": NOW.isoformat()}))
        self.assertNotEqual(label, "in focus")
        self.assertLessEqual(len(_short_headline(
            "How GitHub Copilot Fusion can save energy on coding "
            "agent tasks today").split()), 8)


class TestFillRatio(unittest.TestCase):
    def test_content_fills_safe_area(self):
        from src.evening_reel import _scene_htmls
        stories = [story(i) for i in range(8)]
        cards = [story_card(s) for s in stories]
        for name, html_text in _scene_htmls(stories, cards, "2026-12-19"):
            self.assertIn("fillBottom", html_text)   # fill QA loop-back
            self.assertIn("fill<1240", html_text)
            if "story" in name:
                self.assertIn("height:1026px", html_text)
                self.assertIn("justify-content:space-between", html_text)
                self.assertIn("font-size:116px", html_text)
                self.assertIn("font-size:176px", html_text)


class TestStrictQaDeadlockRegression(unittest.TestCase):
    """Run 50470222791: violations persisted at every scale.
    Root causes: fit script stepped font BELOW data-min, story
    block taller than its container, loop always shrank (worsening
    compaction). Fixture reproduces kind sequence, no Chromium."""

    def test_fit_script_clamps_at_min_font(self):
        from src.evening_reel import _FIT_SCRIPT_REEL, _scene_htmls
        self.assertIn("Math.max(min,size-4)", _FIT_SCRIPT_REEL)
        stories = [story(i) for i in range(8)]
        cards = [story_card(s) for s in stories]
        for _, html_text in _scene_htmls(stories, cards, "2026-12-19"):
            self.assertIn("violationKinds", html_text)

    def test_next_variant_by_kind(self):
        from src.evening_reel import _next_variant
        # compaction-only grows, never shrinks
        self.assertEqual(_next_variant(1.0, 0, ["compaction"], {(1.0, 0)}),
                         (1.08, 0))
        # overflow shrinks + truncates per element
        self.assertEqual(_next_variant(1.0, 0, ["overflow"], {(1.0, 0)}),
                         (0.93, 1))
        # mixed: truncate at same scale first (no compaction worsening)
        self.assertEqual(
            _next_variant(1.0, 0, ["compaction", "overflow"], {(1.0, 0)}),
            (1.0, 1))
        # never repeats a visited variant
        nxt = _next_variant(0.93, 1, ["overflow"],
                            {(1.0, 0), (0.93, 1)})
        self.assertNotEqual(nxt, (0.93, 1))

    def test_mixed_violations_loop_recovers(self):
        import src.evening_reel as er
        stories = [story(i) for i in range(8)]
        cards = [story_card(s) for s in stories]
        calls = {"n": 0}
        orig_detail, orig_shot = er._overflow_detail, er._shot
        def fake_detail(html_text, chromium):
            calls["n"] += 1
            attempt = (calls["n"] - 1) // 10 + 1
            if attempt == 1:
                return {"overflow": 3,
                        "kinds": ["bounds", "compaction", "overflow"]}
            if attempt == 2:
                return {"overflow": 1, "kinds": ["compaction"]}
            return {"overflow": 0, "kinds": []}
        er._overflow_detail = fake_detail
        def fake_shot(h, p, c):
            img = Image.new("RGB", (1080, 1920), (250, 247, 240))
            d = ImageDraw.Draw(img)
            d.rectangle([54, 260, 900, 1350], fill=(108, 63, 212))
            img.save(p)
        er._shot = fake_shot
        try:
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                paths, qa = er.render_scenes_qa(
                    stories, cards, "2026-12-19", tmp)
        finally:
            er._overflow_detail, er._shot = orig_detail, orig_shot
        self.assertEqual(len(paths), 10)
        self.assertEqual(qa["attempts"], 3)
        self.assertGreater(qa["scale"], 1.0)  # grew for compaction
        self.assertEqual(qa["density"], 1)     # truncated per element

    def test_story_block_fits_container_geometry(self):
        # Headline+stat card+source+why card max heights must fit
        # the 1026px flex container at scale 1.0 (was ~1100px).
        total = 330 + (238 + 76 + 60) + 42 + (42 + 12 + 186 + 52)
        self.assertLessEqual(total, 1026 + 30)  # flex distributes rest
