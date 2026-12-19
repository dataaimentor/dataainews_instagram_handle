import json, os, tempfile, unittest
from datetime import datetime, timedelta, timezone
from src.viral_reel import (build_caption, build_script, headline_html,
    highlight_phrase, is_interpretation, label_for, score_viral,
    select_viral_story, _scene_htmls)
from src.instagram_publisher import publish

NOW = datetime(2026, 12, 19, 7, 30, tzinfo=timezone.utc)
def story(title, hours=3, source="Futurism", summary=""):
    return {"title": title, "link": "https://example.com/" + title[:12],
            "summary": summary, "source": source,
            "published": (NOW - timedelta(hours=hours)).isoformat()}

CAT = story("Someone used ChatGPT's newest AI model to understand "
            "cat's language", summary="A viral demo translates cat "
            "sounds into funny human sentences.")
BORING = story("Company reports quarterly database update for "
               "enterprise customers", source="Databricks Blog")
GRIM = story("AI robot crash killed two in factory attack")

class TestViral(unittest.TestCase):
    def test_funny_creepy_beats_boring_and_grim(self):
        self.assertGreater(score_viral(CAT, NOW), score_viral(BORING, NOW))
        self.assertGreater(score_viral(CAT, NOW), score_viral(GRIM, NOW))
    def test_non_tech_rejected(self):
        self.assertEqual(score_viral(story("Local football team wins "
                         "big match"), NOW), float("-inf"))
    def test_select_dedupes_and_widens(self):
        old = story("Scientists discovered a weird talking robot brain",
                    hours=100)
        hist = {"used_links": [CAT["link"]], "used_titles": []}
        picked, info = select_viral_story([CAT, old], hist, now=NOW)
        self.assertEqual(picked["title"], old["title"])
        self.assertEqual(info["window_hours"], 120)
    def test_label_and_interpretation(self):
        self.assertEqual(label_for(CAT, NOW), "BREAKING")
        self.assertEqual(label_for(story("AI cat app", hours=60), NOW),
                         "TRENDING")
        self.assertTrue(is_interpretation(CAT))
        self.assertIn("interpretation", build_script(CAT))
        self.assertIn("interpretation", build_caption(CAT, "2026-12-19",
                                                      "BREAKING"))
    def test_caption_sources_first_no_url_credit(self):
        cap = build_caption(CAT, "2026-12-19", "BREAKING")
        self.assertTrue(cap.startswith("🔗 Comment SOURCES"))
        self.assertNotIn("http", cap)
        self.assertIn("Credit: Futurism", cap)
        self.assertLessEqual(len(cap), 2200)
    def test_script_length_20_35s(self):
        words = len(build_script(CAT).split())
        self.assertTrue(40 <= words <= 90, words)
    def test_red_highlight(self):
        self.assertIn("class='hl'", headline_html(CAT["title"]))
        self.assertTrue(highlight_phrase("AI reads 1992 lips"))
    def test_scenes_safe_and_original(self):
        scenes = _scene_htmls(CAT, "2026-12-19", "BREAKING")
        self.assertEqual(len(scenes), 4)
        joined = "".join(h for _, h in scenes)
        self.assertIn("BREAKING", joined)
        self.assertIn("Credit: Futurism", joined)
        self.assertIn("Comment SOURCES", joined)
        self.assertNotIn("indiainlast24hr", joined.lower())
    def test_slot_guard_distinct(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = os.path.join(tmp, "state.json")
            json.dump({"published": {
                "2026-12-19:reel": {"media_id": "e"},
                "2026-12-19:reel:viral-13": {"media_id": "v13"}}},
                open(state, "w"))
            r13 = publish("reel", "2026-12-19", "cap",
                          video_url="https://x/v.mp4", dry_run=True,
                          state_path=state, slot="viral-13",
                          verifier=lambda u, session=None: True)
            r21 = publish("reel", "2026-12-19", "cap",
                          video_url="https://x/v.mp4", dry_run=True,
                          state_path=state, slot="viral-21",
                          verifier=lambda u, session=None: True)
            self.assertEqual(r13["status"], "already_published")
            self.assertEqual(r21["status"], "dry_run")
            self.assertEqual(r21["key"], "2026-12-19:reel:viral-21")

if __name__ == "__main__":
    unittest.main()
