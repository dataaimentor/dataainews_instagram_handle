import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.carousel_music import (build_video_carousel_payloads,
                                ffmpeg_slide_cmd, music_media_urls,
                                publish_music_carousel,
                                render_video_slides)
from src.music_library import TRACKS, select_track, synth_track_wav


class FakePublisher:
    def __init__(self):
        self.containers = []

    def create_container(self, payload):
        self.containers.append(payload)
        return f"c{len(self.containers)}"

    def wait_until_finished(self, cid, attempts=30, delay=10):
        return True

    def publish_container(self, cid, caption=None):
        return "m1", "https://www.instagram.com/p/TEST/"


class CarouselMusicTests(unittest.TestCase):
    def test_payloads_video_children(self):
        p = build_video_carousel_payloads(
            [f"https://x/{i}.mp4" for i in range(10)], "cap")
        self.assertTrue(all(c["media_type"] == "VIDEO" and
                            c["is_carousel_item"] == "true"
                            for c in p["children"]))
        self.assertEqual(p["parent"]["media_type"], "CAROUSEL")

    def test_urls_evening_folder(self):
        self.assertEqual(
            music_media_urls("2026-12-26", ["01.mp4"],
                             raw_base="https://raw/x/main"),
            ["https://raw/x/main/published-music/2026-12-26/01.mp4"])

    def test_track_rotation_and_synth(self):
        self.assertNotEqual(select_track("2026-12-26", {})["category"],
                            select_track("2026-12-27", {})["category"])
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "t.wav")
            info = synth_track_wav(path, TRACKS[0], 1.0)
            self.assertGreater(os.path.getsize(path), 80000)
            self.assertEqual(info["track_id"], "acoustic-01")

    def test_ffmpeg_cmd(self):
        joined = " ".join(ffmpeg_slide_cmd("a.jpg", "t.wav", 10.0, "a.mp4"))
        self.assertNotIn("zoompan", joined)
        self.assertNotIn("zoom", joined)
        self.assertIn("scale=1080:1350", joined)
        self.assertIn("atrim=start=10.0:end=15.0", joined)

    def test_render_mocked(self):
        with tempfile.TemporaryDirectory() as td:
            for i in range(10):
                Path(td, f"{i:02d}.jpg").write_bytes(b"x")
            Path(td, "metadata.json").write_text("{}")

            class R:
                returncode = 0
                stderr = ""

            def runner(cmd, capture_output, text):
                Path(cmd[-1]).write_bytes(b"mp4")
                return R()

            mp4s = render_video_slides(
                td, "2026-12-26", runner=runner,
                history_path=os.path.join(td, "music_history.json"))
            self.assertEqual(len(mp4s), 10)
            meta = json.load(open(os.path.join(td, "metadata.json")))
            self.assertEqual(meta["music"]["kind"],
                             "original_procedural_synth_cc0")
            self.assertIn(meta["music"]["category"], ("acoustic", "dj"))
            self.assertTrue(meta["music"]["name"])

    def test_publish_guard_separate(self):
        with tempfile.TemporaryDirectory() as td:
            state = os.path.join(td, "state.json")
            json.dump({"published": {
                "2026-12-26:carousel": {"media_id": "morning"}}},
                open(state, "w"))
            pub = FakePublisher()
            urls = [f"https://x/{i}.mp4" for i in range(10)]
            with patch.dict(os.environ, {"AUTO_PUBLISH": "true"}):
                r = publish_music_carousel(
                    "2026-12-26", "cap", urls, dry_run=False,
                    state_path=state, publisher=pub,
                    verifier=lambda u, session=None: True)
            self.assertEqual(r["status"], "published")
            saved = json.load(open(state))["published"]
            self.assertEqual(saved["2026-12-26:carousel"]["media_id"],
                             "morning")
            r2 = publish_music_carousel(
                "2026-12-26", "cap", urls, dry_run=False,
                state_path=state, publisher=pub,
                verifier=lambda u, session=None: True)
            self.assertEqual(r2["status"], "already_published")

    def test_card_qa_cover_overflow_recovery(self):
        from src.story_cards import build_card_with_qa, validate_card
        story = {
            "title": ("Extraordinarily long announcement about a brand "
                      "new autonomous agent platform for enterprise "
                      "data teams everywhere today"),
            "summary": ("Subscribe now. Read more. " + "word " * 120
                        + "Revenue hit $999 billion in 42 countries."),
            "source": "Example News", "link": "",
            "published": "2026-12-25"}
        card = build_card_with_qa(story)
        self.assertLessEqual(len(card["title"]), 120)
        self.assertEqual(validate_card(story, card), [])
        story2 = dict(story, summary="Short summary with no numbers.")
        card2 = build_card_with_qa(story2)
        self.assertEqual(validate_card(story2, card2), [])

    def test_dry_run(self):
        pub = FakePublisher()
        r = publish_music_carousel(
            "2026-12-26", "cap", ["https://x/1.mp4"] * 10, dry_run=True,
            state_path="/nonexistent/state.json", publisher=pub)
        self.assertEqual(r["status"], "dry_run")
        self.assertEqual(pub.containers, [])


if __name__ == "__main__":
    unittest.main()
