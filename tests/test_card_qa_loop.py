"""Regression: 2026-12-19 QA failures (cross-story $1B FTC stats in EFF
slide, '(opens in a new window)' junk, truncated CHATGPT headline)."""
import os, sys, unittest
from unittest.mock import patch
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.caption_generator import clean_text
from src.story_cards import (build_card_with_qa, headline_html, story_card,
                             validate_card)

EFF = {"title": "EFF calls on Google to let everyone turn off AI in Search, "
                "launches an AI-removing extension",
       "summary": "The digital rights group also introduced a free browser "
                  "extension that removes AI-generated summaries from "
                  "Google and Bing.",
       "source": "TechCrunch AI", "link": "https://techcrunch.com/eff",
       "published": "2026-12-18"}
PAGE = ("<html><body>"
        "<p>The FTC announced a $1 billion settlement with a data broker, "
        "the largest privacy penalty this year for 40 million users.</p>"
        "<p>EFF said Google should let everyone turn off AI in Search, and "
        "its extension removes AI summaries.</p>"
        "<p>Read more (opens in a new window). Subscribe now.</p>"
        "</body></html>")

class _Resp:
    def read(self, n=-1): return PAGE.encode()
    def __enter__(self): return self
    def __exit__(self, *a): return False

class CardQALoopTests(unittest.TestCase):
    def test_no_cross_story_stats(self):
        with patch("src.story_cards.urllib.request.urlopen",
                   return_value=_Resp()):
            card = build_card_with_qa(dict(EFF))
        for bad in ("$1", "FTC", "40"):
            self.assertNotIn(bad, str(card))
        self.assertEqual(validate_card(EFF, card), [])

    def test_scrape_junk_stripped(self):
        self.assertNotIn("new window", clean_text(
            "Great story (opens in a new window) today"))
        card = build_card_with_qa(dict(EFF, summary=
            "EFF launched an extension (opens in a new window) that "
            "removes AI summaries."))
        self.assertNotIn("new window", str(card).lower())

    def test_validate_catches_foreign_and_junk(self):
        card = story_card(dict(EFF), enrich=False)
        card["stats"] = [("$1B", "FTC settlement")]
        card["subtitle"] = "Details (opens in a new window) here."
        errors = validate_card(EFF, card)
        self.assertTrue(any("not in own story" in e for e in errors))
        self.assertTrue(any("junk" in e for e in errors))

    def test_headline_not_truncated(self):
        plain = headline_html(
            "How a small wealth firm puts ChatGPT, Codex, and dots to work"
        ).replace("<br>", " ")
        self.assertFalse(plain.rstrip(".").endswith("ChatGPT</span>"), plain)
        self.assertIn("to work", __import__("re").sub(r"<[^>]+>","",plain).lower())

    def test_why_story_specific(self):
        self.assertIn("EFF", story_card(dict(EFF), enrich=False)["why"])

if __name__ == "__main__":
    unittest.main()
