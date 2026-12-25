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
                                render_video_slides, synth_track_wav,
                                variation_for_date)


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

    def test_variation_and_synth(self):
        self.assertNotEqual(variation_for_date("2026-12-26"),
                            variation_for_date("2026-12-27"))
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "t.wav")
            synth_track_wav(path, "2026-12-26", 1.0)
            self.assertGreater(os.path.getsize(path), 80000)

    def test_ffmpeg_cmd(self):
        joined = " ".join(ffmpeg_slide_cmd("a.jpg", "t.wav", 10.0, "a.mp4"))
        self.assertIn("zoompan", joined)
        self.assertIn("atrim=start=10.0:end=15.0", joined)
        self.assertIn("1080x1350", joined)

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

            mp4s = render_video_slides(td, "2026-12-26", runner=runner)
            self.assertEqual(len(mp4s), 10)
            meta = json.load(open(os.path.join(td, "metadata.json")))
            self.assertEqual(meta["music"]["kind"], "original_synth_cc0")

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

    def test_dry_run(self):
        pub = FakePublisher()
        r = publish_music_carousel(
            "2026-12-26", "cap", ["https://x/1.mp4"] * 10, dry_run=True,
            state_path="/nonexistent/state.json", publisher=pub)
        self.assertEqual(r["status"], "dry_run")
        self.assertEqual(pub.containers, [])


if __name__ == "__main__":
    unittest.main()
