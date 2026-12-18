import os
import re
import subprocess

import numpy as np
import soundfile as sf


def _clean(script):
    text = re.sub(r"\*\*\[?[^\]*]+\]?\*\*:?", " ", script or "")
    text = re.sub(r"#[A-Za-z0-9_]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def generate_voice(script, outdir):
    """Local English narration: Kokoro first, espeak-ng fallback.

    Returns WAV path or None. espeak-ng is installed by the reel workflow,
    so a Kokoro/model-download failure no longer kills the whole run.
    """
    text = _clean(script)
    path = os.path.join(outdir, 'voiceover.wav')
    try:
        from kokoro import KPipeline
        pipeline = KPipeline(lang_code='a')
        pieces = []
        for _, _, audio in pipeline(text, voice=os.getenv('KOKORO_VOICE', 'af_heart'), speed=1.0):
            if audio is not None:
                pieces.append(np.asarray(audio, dtype=np.float32).reshape(-1))
        if pieces:
            sf.write(path, np.concatenate(pieces), 24000)
            return path
        print('Kokoro returned no audio; trying espeak-ng')
    except Exception as exc:
        print('Kokoro voice generation unavailable:', repr(exc))
    try:
        subprocess.run(
            ['espeak-ng', '-v', 'en-us', '-s', '165', '-w', path, text],
            check=True, capture_output=True, text=True, timeout=300)
        if os.path.exists(path) and os.path.getsize(path) > 10000:
            print('Voice generated with espeak-ng fallback')
            return path
    except Exception as exc:
        print('espeak-ng fallback failed:', repr(exc))
    return None
