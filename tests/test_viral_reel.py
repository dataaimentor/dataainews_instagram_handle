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

class TestViralAudio(unittest.TestCase):
    def test_funny_visual_is_music_only(self):
        from src.viral_audio import choose_audio_mode
        a = choose_audio_mode(CAT, "viral-13", "2026-12-19")
        self.assertEqual(a["mode"], "music")
        self.assertEqual(a["bed"], "funny")

    def test_creepy_is_tense_bed(self):
        from src.viral_audio import choose_audio_mode
        s = story("Creepy humanoid robot face mirrors your emotion",
                  summary="A haunted-looking robot demo went viral.")
        a = choose_audio_mode(s, "viral-21", "2026-12-19")
        self.assertEqual(a["bed"], "tense")

    def test_complex_story_gets_voiceover(self):
        from src.viral_audio import choose_audio_mode
        s = story("Researchers announce quantum chip architecture "
                  "benchmark for enterprise model training",
                  summary="The framework protocol dataset results "
                          "show billion parameter infrastructure "
                          "gains across semiconductor policy studies. " * 4)
        self.assertEqual(choose_audio_mode(s)["mode"], "voiceover")

    def test_borderline_alternates_by_slot_and_day(self):
        from src.viral_audio import choose_audio_mode
        s = story("Talking AI gadget surprises everyone",
                  summary="It surprised everyone.")
        modes = {choose_audio_mode(s, slot, day)["mode"]
                 for slot in ("viral-13", "viral-21")
                 for day in ("2026-12-19", "2026-12-20")}
        self.assertEqual(modes, {"music", "voiceover"})

    def test_synth_beds_are_original_valid_wav(self):
        import wave
        from src.viral_audio import synth_bed
        with tempfile.TemporaryDirectory() as tmp:
            for bed in ("drums", "funny", "tense", "suspense"):
                path = synth_bed(bed, os.path.join(tmp, bed + ".wav"),
                                 duration=3.0, seed=7)
                with wave.open(path) as wf:
                    frames = wf.readframes(wf.getnframes())
                    self.assertAlmostEqual(
                        wf.getnframes() / wf.getframerate(), 3.0, places=1)
                self.assertTrue(any(frames))  # not silent
                again = synth_bed(bed, os.path.join(tmp, bed + "2.wav"),
                                  duration=3.0, seed=7)
                self.assertEqual(open(path, "rb").read(),
                                 open(again, "rb").read())

    def test_music_mode_big_captions_and_credit(self):
        scenes = _scene_htmls(CAT, "2026-12-19", "BREAKING",
                              big_captions=True)
        self.assertIn("font-size:56px", "".join(h for _, h in scenes))
        self.assertIn("Original synth audio",
                      build_caption(CAT, "2026-12-19", "BREAKING"))


class TestSuspenseReference(unittest.TestCase):
    def test_copying_comparison_is_music_only_suspense(self):
        from src.viral_audio import choose_audio_mode
        got = choose_audio_mode(
            {"title": "Is OpenAI copying this open-source repo?",
             "summary": "Deja vu, twice makes you wonder."})
        self.assertEqual((got["mode"], got["bed"]), ("music", "suspense"))
