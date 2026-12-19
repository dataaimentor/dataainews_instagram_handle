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
        self.assertIn("Evening brief", script)

    def test_long_text_fits_box(self):
        im = Image.new("RGB", (1080, 1920), "black")
        draw = ImageDraw.Draw(im)
        overflow = fit_text(draw, " ".join(["extremelylongheadlineword"]*30),
                            (90, 100, 990, 320), 72, bold=True)
        self.assertFalse(overflow)

if __name__ == "__main__":
    unittest.main()
