import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.caption_generator import build_carousel_caption
from src.carousel_pipeline import (build_metadata, cover_title,
                                   generate_package, validate_package)
from src.render_carousel import cover_html, cta_html, story_html
from src.story_cards import extract_stats, story_card

FIXTURE = Path(__file__).parent / "fixtures" / "stories.json"
STORIES = json.load(open(FIXTURE, encoding="utf-8"))
CARDS = [story_card(s) for s in STORIES]


class ExtractionTests(unittest.TestCase):
    def test_stats_are_verbatim_from_source(self):
        stats = extract_stats(STORIES[1]["title"], STORIES[1]["summary"])
        bigs = [b for b, _ in stats]
        self.assertIn("$4B", bigs)
        self.assertIn("$236B", bigs)

    def test_card_shape(self):
        for card in CARDS:
            self.assertEqual(len(card["stats"]), 3)
            self.assertEqual(len(card["details"]), 3)
            self.assertTrue(card["category"])
            self.assertIn("example.com", card["source_footer"])


    def test_stat_cards_meaningful_when_no_numbers(self):
        c = story_card({"title": "Pushing natural conversations with Gemini Live and Gemini Live Duplex",
                        "summary": "Google DeepMind shares progress on natural conversation models for voice assistants and realtime dialogue.",
                        "source": "Google DeepMind Blog", "link": "", "published": "2026-12-16"})
        bigs = [x[0] for x in c["stats"]]
        self.assertFalse(any(b in {"Data", "Model", "2026-12-16"} or "Blog" in b for b in bigs), bigs)
        self.assertTrue(any("Gemini" in b for b in bigs), bigs)


class CaptionMetadataTests(unittest.TestCase):
    def test_caption_dec17_structure(self):
        caption = build_carousel_caption(STORIES, CARDS, "18 December 2026",
                                         "Hook line.")
        self.assertTrue(caption.startswith("🚀 Data AI News | 18 December 2026"))
        self.assertIn("8 Data + AI updates from the last 72 hours you can't skip:", caption)
        self.assertIn("Which story changes your STACK? Comment the slide number 👇", caption)
        self.assertIn("Follow @dataaimentor for daily Data, AI, Cloud & Agentic AI updates.", caption)
        self.assertIn("📚 Sources", caption)
        self.assertNotIn("Comment BRIEF", caption)
        self.assertLessEqual(len(caption), 2200)
        self.assertGreaterEqual(caption.count("#"), 15)

    def test_metadata_dec17_structure(self):
        plain, _ = cover_title(CARDS)
        meta = build_metadata(STORIES, CARDS, "2026-12-18", plain, "sub")
        self.assertEqual(meta["weekday"], "Friday")
        self.assertEqual(meta["cover_layout"], "Hand-drawn Caveat + Kalam (default)")
        self.assertEqual(meta["window_ist"], "2026-12-16 to 2026-12-18 (inclusive)")
        self.assertEqual([s["slide"] for s in meta["stories"]], list(range(2, 10)))
        self.assertTrue(all(s["sources"][0].startswith("https://")
                            for s in meta["stories"]))


class TemplateTests(unittest.TestCase):
    def test_cover_has_six_pills_plus_two_more(self):
        _, html_title = cover_title(CARDS)
        html = cover_html(CARDS, html_title, "8 Data + AI moves", "18 Dec 2026")
        self.assertIn("Plus <span class=\"coral\">2 more</span> you can't skip", html)
        self.assertIn("Swipe for the 8 stories", html)
        self.assertIn("TODAY", html)
        self.assertIn("1/10", html)

    def test_story_and_cta_structure(self):
        html = story_html(CARDS[0], 2, "18 Dec 2026")
        self.assertIn("Why it matters:", html)
        self.assertIn("Source:</b> example.com", html)
        self.assertIn("2/10", html)
        cta = cta_html("18 Dec 2026")
        self.assertIn("your <span class=\"coral\">STACK</span>?", cta)
        self.assertIn("Drop the slide number in the comments.", cta)
        self.assertIn("@dataainews · @dataaimentor", cta)
        self.assertIn("Tap ❤️", cta)


class PackageTests(unittest.TestCase):
    def test_fewer_than_eight_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                generate_package(STORIES[:5], out_root=tmp, date_str="2026-12-18")

    def test_fixture_package_renders_2160x2700(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            package_dir, manifest = generate_package(
                STORIES, out_root=tmp, date_str="2026-12-18")
            self.assertEqual(manifest["slide_count"], 10)
            self.assertEqual(validate_package(package_dir), [])
            names = sorted(os.listdir(package_dir))
            self.assertIn("01-cover.jpg", names)
            self.assertIn("10-cta.jpg", names)
            self.assertIn("caption.txt", names)
            self.assertIn("metadata.json", names)
            for name in names:
                if name.endswith(".jpg"):
                    with Image.open(os.path.join(package_dir, name)) as im:
                        self.assertEqual(im.size, (2160, 2700))
                        self.assertEqual(im.format, "JPEG")


if __name__ == "__main__":
    unittest.main()

