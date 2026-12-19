"""Voice-over on CPU, open models only — same engine as the guides repo.

Kokoro-82M via kokoro-onnx (Apache-2.0) is the voice: model files
kokoro-v1.0.onnx + voices-v1.0.bin from thewh1teagle/kokoro-onnx releases,
voice am_michael (guides' primary), speed 1.02. The old torch `kokoro`
package broke in Actions (torch.jit has no attribute 'script') and every
reel fell back to robotic espeak-ng; kokoro-onnx needs no torch.

Fallback order: Kokoro-ONNX -> Piper en_US-lessac-medium (MIT) ->
espeak-ng LAST with a loud ::warning:: so a bad voice is never silent.
"""

from __future__ import annotations

import os
import re
import subprocess
import urllib.request
from functools import lru_cache
from pathlib import Path

try:  # light CI has no audio deps; module must still import there
    import numpy as np
    import soundfile as sf
except ImportError:  # generate_voice falls through to espeak-ng
    np = None
    sf = None

SR = 24000
VOICE = os.getenv("KOKORO_VOICE", "am_michael")
SPEED = float(os.getenv("KOKORO_SPEED", "1.02"))

KOKORO_DIR = Path(os.environ.get("KOKORO_DIR", Path.home() / ".cache" / "kokoro"))
KOKORO_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
KOKORO_FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")

PIPER_DIR = Path(os.environ.get("PIPER_DIR", Path.home() / ".cache" / "piper"))
PIPER_VOICE = os.getenv("PIPER_VOICE", "en_US-lessac-medium")
PIPER_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/{loc}/{name}/{q}/{voice}.onnx"

SAY = [(r"@?dataainews", "Data A.I. News"), (r"@?dataaimentor", "Data A.I. Mentor"),
       (r"\bSQL\b", "sequel"), (r"\bAPI\b", "A P I"), (r"\bAPIs\b", "A P Is"),
       (r"\bLLMs?\b", "L L M"), (r"\bAWS\b", "A W S"), (r"\bGCP\b", "G C P"),
       (r"\bAI\b", "A.I."), (r"\bJSON\b", "jay-son"), (r"->|→", " to "), (r"`", "")]


def _clean(script):
    text = re.sub(r"\*\*\[?[^\]*]+\]?\*\*:?", " ", script or "")
    text = re.sub(r"#[A-Za-z0-9_]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def spoken(text: str) -> str:
    out = _clean(text)
    for pat, rep in SAY:
        out = re.sub(pat, rep, out)
    return re.sub(r"\s+", " ", out).strip()


def _download(url: str, path: Path, min_size: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.stat().st_size < min_size:
        tmp = path.with_suffix(path.suffix + ".part")
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(path)
    return path


@lru_cache(maxsize=1)
def _kokoro_engine():
    from kokoro_onnx import Kokoro
    model = _download(KOKORO_BASE + KOKORO_FILES[0], KOKORO_DIR / KOKORO_FILES[0], 1_000_000)
    voices = _download(KOKORO_BASE + KOKORO_FILES[1], KOKORO_DIR / KOKORO_FILES[1], 1_000_000)
    return Kokoro(str(model), str(voices))


def _kokoro(text: str) -> tuple[np.ndarray, int]:
    samples, sr = _kokoro_engine().create(spoken(text), voice=VOICE, speed=SPEED, lang="en-us")
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    if samples.size < sr * 0.5 or float(np.abs(samples).max()) < 0.01:
        raise RuntimeError(f"Kokoro produced silent or empty audio for voice {VOICE}")
    return samples, int(sr)


@lru_cache(maxsize=1)
def _piper_engine():
    from piper import PiperVoice
    loc, name, q = PIPER_VOICE.split("-", 2)
    url = PIPER_BASE.format(loc=loc, name=name, q=q, voice=PIPER_VOICE)
    onnx = _download(url, PIPER_DIR / f"{PIPER_VOICE}.onnx", 100)
    _download(url + ".json", PIPER_DIR / f"{PIPER_VOICE}.onnx.json", 100)
    return PiperVoice.load(str(onnx))


def _piper(text: str) -> tuple[np.ndarray, int]:
    pv = _piper_engine()
    sr = int(getattr(pv.config, "sample_rate", 22050))
    try:  # piper-tts >= 1.3: synthesize() yields AudioChunk objects
        chunks = list(pv.synthesize(spoken(text)))
        samples = np.concatenate([np.asarray(c.audio_float_array, dtype=np.float32) for c in chunks])
    except TypeError:  # piper-tts 1.2: synthesize_stream_raw() yields int16 bytes
        raw = b"".join(pv.synthesize_stream_raw(spoken(text)))
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
    if samples.size < sr * 0.5 or float(np.abs(samples).max()) < 0.01:
        raise RuntimeError(f"Piper produced silent or empty audio for voice {PIPER_VOICE}")
    return samples, sr


def _resample(samples: np.ndarray, sr: int, target: int = SR) -> np.ndarray:
    if sr == target:
        return samples
    n = int(round(samples.size * target / sr))
    return np.interp(np.linspace(0, samples.size - 1, n), np.arange(samples.size), samples).astype(np.float32)


def generate_voice(script, outdir):
    """Narration WAV: Kokoro-ONNX (guides voice) -> Piper -> espeak-ng last.

    Returns WAV path or None. espeak-ng is robotic, so reaching it prints a
    loud GitHub Actions ::warning:: instead of silently shipping bad voice.
    """
    text = _clean(script)
    if not text:
        return None
    path = os.path.join(outdir, "voiceover.wav")
    os.makedirs(outdir, exist_ok=True)
    errors = []
    engines = (("kokoro-onnx", _kokoro), ("piper", _piper))
    if np is None or sf is None:
        errors.append("numpy/soundfile not installed")
        engines = ()
    for name, fn in engines:
        try:
            samples, sr = fn(text)
            sf.write(path, _resample(samples, sr), SR)
            print(f"Voice generated with {name} ({VOICE if name == 'kokoro-onnx' else PIPER_VOICE})")
            return path
        except Exception as exc:  # noqa: BLE001 - try next engine
            errors.append(f"{name}: {type(exc).__name__}: {str(exc)[:160]}")
            print(f"[tts] {errors[-1]}; trying next engine", flush=True)
    print("::warning::VOICE QUALITY: Kokoro-ONNX and Piper both failed "
          f"({' | '.join(errors)}); falling back to robotic espeak-ng. Fix TTS deps/cache.")
    try:
        subprocess.run(["espeak-ng", "-v", "en-us", "-s", "165", "-w", path, spoken(text)],
                       check=True, capture_output=True, text=True, timeout=300)
        if os.path.exists(path) and os.path.getsize(path) > 10000:
            return path
    except Exception as exc:  # noqa: BLE001
        print("::warning::espeak-ng fallback also failed:", repr(exc))
    return None
