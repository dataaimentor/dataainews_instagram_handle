import os, tempfile, unittest
from PIL import Image, ImageDraw
from src.visual_qa import analyze_frame

def frame(path, bottom, top=260):
    img = Image.new("RGB", (1080, 1920), (250, 247, 240))
    d = ImageDraw.Draw(img)
    d.rectangle([54, top, 900, top + 80], fill=(27, 35, 64))       # header
    d.rectangle([54, 420, 900, 760], fill=(108, 63, 212))          # headline
    d.rectangle([54, 800, 900, bottom], fill=(222, 233, 255))      # cards
    d.rectangle([54, 800, 900, bottom], outline=(27, 35, 64), width=6)
    img.save(path)

class TestStrictVisualQA(unittest.TestCase):
    def test_compacted_fixture_fails(self):
        # Incident shape: content ends ~1180, huge empty bottom band.
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "f.png"); frame(p, bottom=1180)
            v = analyze_frame(p)
            self.assertTrue(any("compacted" in x for x in v), v)
    def test_filled_frame_passes(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "f.png"); frame(p, bottom=1350)
            self.assertEqual(analyze_frame(p), [])
    def test_right_rail_and_top_zone_fail(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "f.png"); frame(p, bottom=1350)
            img = Image.open(p); d = ImageDraw.Draw(img)
            d.rectangle([980, 600, 1070, 900], fill=(0, 0, 0))
            d.rectangle([100, 40, 800, 200], fill=(0, 0, 0))
            img.save(p)
            v = analyze_frame(p)
            self.assertTrue(any("rail" in x for x in v), v)
            self.assertTrue(any("top" in x for x in v), v)
    def test_strict_script_in_scenes(self):
        from src.evening_reel import _SAFE_SCRIPT
        for needle in ("safe > *", "fill<1240", "data-min",
                       "lineHeight", "fr.bottom"):
            self.assertIn(needle, _SAFE_SCRIPT)
    def test_qa_unknown_never_publishes(self):
        import src.evening_reel as er
        from src.story_cards import story_card
        stories = [{"title": f"Story {i} launches", "source": "X",
                    "summary": "s", "link": f"https://x/{i}"}
                   for i in range(8)]
        orig = er._overflow_detail
        er._overflow_detail = lambda h, c: None
        try:
            with tempfile.TemporaryDirectory() as t:
                with self.assertRaises(RuntimeError):
                    er.render_scenes_qa(stories,
                        [story_card(s) for s in stories],
                        "2026-12-19", t)
        finally:
            er._overflow_detail = orig

if __name__ == "__main__":
    unittest.main()
