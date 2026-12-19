import io, json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from audio.select_audio import (analyse_scene, freesound_discover,
                                mix_sfx, select_sfx)
from audio.validate_audio import load_manifest, validate_entry, validate_manifest


class TestAudioIntelligence(unittest.TestCase):
    def test_manifest_50_plus_valid(self):
        m = load_manifest()
        self.assertGreaterEqual(len(m["assets"]), 50)
        self.assertEqual(validate_manifest(m), [])

    def test_funny_news(self):
        plan = select_sfx(["Funny cat learns to talk, hilarious meme"])
        self.assertEqual(plan[0]["category"], "funny-reactions")

    def test_serious_breaking_no_funny(self):
        plan = select_sfx(["Court lawsuit after crash, victims injured"])
        self.assertNotEqual(plan[0]["category"], "funny-reactions")
        self.assertTrue(analyse_scene("suicide lawsuit death")["sensitive"])

    def test_tech_launch(self):
        plan = select_sfx(["ChatGPT AI model launch update on Windows"])
        self.assertIn(plan[0]["category"], ("technology", "anime-hype"))

    def test_missing_asset_never_fails(self):
        self.assertEqual(mix_sfx("/nonexistent.wav",
                                 [{"file": "nope.wav", "at_seconds": 0,
                                   "volume": 0.1}], "/tmp/x.wav"),
                         "/nonexistent.wav")
        self.assertEqual(select_sfx(["anything"], manifest={"assets": []}),
                         [])

    def test_invalid_licence_rejected(self):
        bad = dict(load_manifest()["assets"][0], licence="CC-BY-NC")
        self.assertTrue(validate_entry(bad))
        bad2 = dict(load_manifest()["assets"][0], licence="")
        self.assertTrue(validate_entry(bad2))

    def test_freesound_unavailable(self):
        self.assertEqual(freesound_discover("cat", api_key=""), [])
        def boom(req, timeout=15):
            raise OSError("down")
        self.assertEqual(freesound_discover("cat", api_key="k",
                                            opener=boom), [])

    def test_freesound_cc_filter(self):
        payload = {"results": [
            {"id": 1, "name": "a", "username": "u",
             "license": "Creative Commons 0", "url": "https://x/1",
             "tags": [], "duration": 1},
            {"id": 2, "name": "b", "username": "u",
             "license": "Attribution Noncommercial",
             "url": "https://x/2", "tags": [], "duration": 1}]}
        class R(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *a): pass
        out = freesound_discover(
            "cat", api_key="k",
            opener=lambda req, timeout=15: R(json.dumps(payload).encode()))
        self.assertEqual([o["id"] for o in out], ["freesound-1"])

    def test_anti_repeat(self):
        scenes = ["funny cat meme"] * 4
        plan = select_sfx(scenes)
        self.assertEqual(len({p["asset_id"] for p in plan}), 4)


if __name__ == "__main__":
    unittest.main()
