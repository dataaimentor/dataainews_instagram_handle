import os
import sys
import unittest
from unittest import mock

try:
    import numpy as np
    import soundfile  # noqa: F401
except ImportError as exc:  # light CI without audio deps
    raise unittest.SkipTest(f"audio deps unavailable: {exc}")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src import voice_generator as vg


def _tone(sr=24000, secs=1.0):
    return (np.sin(np.linspace(0, 440 * secs, int(sr * secs))) * 0.5).astype(np.float32), sr


def test_guides_engine_config():
    assert vg.VOICE == "am_michael"  # guides primary voice
    assert vg.KOKORO_FILES == ("kokoro-v1.0.onnx", "voices-v1.0.bin")
    assert vg.PIPER_VOICE == "en_US-lessac-medium"
    req = open(os.path.join(os.path.dirname(__file__), "..", "requirements.txt")).read()
    assert "kokoro-onnx" in req and "piper-tts" in req
    assert "\nkokoro==" not in req  # torch kokoro broke in Actions


def test_spoken_expansions():
    assert "Data A.I. News" in vg.spoken("@dataainews AI news #breaking")
    assert "A P I" in vg.spoken("new API")


def test_kokoro_first(tmp_path):
    with mock.patch.object(vg, "_kokoro", return_value=_tone()) as k, \
         mock.patch.object(vg, "_piper") as p:
        out = vg.generate_voice("Hello AI news", str(tmp_path))
    assert out and os.path.getsize(out) > 1000 and k.called and not p.called


def test_piper_second(tmp_path):
    with mock.patch.object(vg, "_kokoro", side_effect=RuntimeError("boom")), \
         mock.patch.object(vg, "_piper", return_value=_tone(22050)) as p:
        out = vg.generate_voice("Hello AI news", str(tmp_path))
    assert out and p.called


def test_espeak_last_loud_warning(tmp_path, capsys):
    def fake_run(cmd, **kw):
        import soundfile as sf
        sf.write(cmd[cmd.index("-w") + 1], _tone()[0], 24000)
        return mock.Mock(returncode=0)
    with mock.patch.object(vg, "_kokoro", side_effect=RuntimeError("boom")), \
         mock.patch.object(vg, "_piper", side_effect=RuntimeError("bang")), \
         mock.patch.object(vg.subprocess, "run", side_effect=fake_run):
        out = vg.generate_voice("Hello AI news", str(tmp_path))
    assert out and "::warning::VOICE QUALITY" in capsys.readouterr().out
