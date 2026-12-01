import os
import numpy as np
import soundfile as sf


def generate_voice(script, outdir):
    """Generate local English narration with Kokoro. Returns WAV path or None."""
    try:
        from kokoro import KPipeline
        pipeline = KPipeline(lang_code='a')
        pieces=[]
        for _, _, audio in pipeline(script, voice=os.getenv('KOKORO_VOICE','af_heart'), speed=1.0):
            if audio is not None:
                pieces.append(np.asarray(audio, dtype=np.float32).reshape(-1))
        if not pieces:
            return None
        audio=np.concatenate(pieces)
        path=os.path.join(outdir,'voiceover.wav')
        sf.write(path,audio,24000)
        return path
    except Exception as exc:
        print('Kokoro voice generation unavailable:', repr(exc))
        return None
