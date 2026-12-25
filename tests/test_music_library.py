import math
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.music_library import (TRACKS, manifest, render_samples,
                               select_track, synth_track_wav)


class MusicLibraryTests(unittest.TestCase):
    def test_forty_tracks_split(self):
        self.assertEqual(len(TRACKS), 40)
        self.assertEqual(
            sum(t["category"] == "acoustic" for t in TRACKS), 20)
        self.assertEqual(sum(t["category"] == "dj" for t in TRACKS), 20)
        self.assertEqual(len({t["id"] for t in TRACKS}), 40)
        self.assertEqual(len({t["name"] for t in TRACKS}), 40)
        m = manifest()
        self.assertEqual((m["count"], m["acoustic"], m["dj"]), (40, 20, 20))

    def test_rotation_anti_repeat_and_alternates(self):
        history, picks = {}, []
        for d in range(40):
            ds = (date(2026, 12, 27) + timedelta(days=d)).isoformat()
            track = select_track(ds, history)
            picks.append(track)
            history[ds] = {"track_id": track["id"]}
        # No repeat within any 14-day window.
        ids = [t["id"] for t in picks]
        for i in range(len(ids)):
            self.assertNotIn(ids[i], ids[max(0, i - 14):i])
        cats = [t["category"] for t in picks]
        self.assertTrue(all(cats[i] != cats[i + 1]
                            for i in range(len(cats) - 1)))

    def test_audio_loud_no_clipping(self):
        for track_id in ("acoustic-01", "acoustic-10", "dj-01", "dj-20"):
            track = [t for t in TRACKS if t["id"] == track_id][0]
            samples = render_samples(track, 2.0)
            peak = max(abs(v) for v in samples)
            rms = math.sqrt(sum(v * v for v in samples) / len(samples))
            self.assertLessEqual(peak, 0.95, track_id)
            self.assertGreater(rms, 0.12, track_id)  # loud, not dull

    def test_synth_wav_written(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "t.wav")
            info = synth_track_wav(path, TRACKS[0], 1.0)
            self.assertGreater(os.path.getsize(path), 80000)
            self.assertEqual(info["category"], "acoustic")


if __name__ == "__main__":
    unittest.main()
