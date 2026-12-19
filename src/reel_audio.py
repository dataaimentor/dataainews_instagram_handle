"""Soft reel audio for ALL @dataainews reels (evening + viral).

Reference style (@shipwithoutcode explainer): soft narration, light
background music bed ducked under the voice, short scene SFX/clips.
Bed is an original synth pad (guides ambient-bed pattern, no copyrighted
audio), mixed with ffmpeg sidechain ducking + fades + limiter so the
narration stays clear and nothing clips. Scene SFX come from the audio
intelligence library (audio/select_audio.py). Optional: any failure
returns the narration unchanged, a reel never fails for audio dressing.
"""
from __future__ import annotations

import json
import os
import subprocess

try:  # light CI has no audio deps; dressing is optional anyway
    import numpy as np
    import soundfile as sf
except ImportError:
    np = None
    sf = None

SR = 24000
BED_GAIN = 0.05          # soft pad level before ducking (guides level)
DUCK_THRESHOLD = 0.02    # sidechain: narration pushes bed down


def soft_bed(seconds: float, seed: int = 0) -> np.ndarray:
    """Quiet synthesized pad so the reel never sits in dead silence."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(SR * max(seconds, 1.0))) / SR
    roots = rng.choice([110.0, 123.47, 130.81, 146.83, 164.81], size=4)
    out = np.zeros_like(t)
    for i, f in enumerate(roots):
        seg = (t // 4.0).astype(int) % 4 == i
        for mult in (1, 1.5, 2, 2.5):
            out += seg * np.sin(2 * np.pi * f * mult * t) / 4
    # Sparse soft plucks over the pad (suspense-reference pattern,
    # original notes): one quiet minor pluck every 2s, long decay.
    pluck_root = float(rng.choice([220.0, 246.94, 261.63]))
    for k, semi in enumerate((0, 3, 7, 3, 10, 7, 3, 0) * 8):
        start = k * 2.0
        if start >= seconds:
            break
        tt = t - start
        seg = tt >= 0
        f = pluck_root * (2 ** (semi / 12))
        out = out + seg * np.sin(2 * np.pi * f * np.maximum(tt, 0)) * np.exp(-np.maximum(tt, 0) * 1.8) * 0.35
    env = np.minimum(1, np.minimum(t / 1.0, (seconds - t) / 1.0))
    return (out * env * BED_GAIN).astype(np.float32)


def mix_soft_bed(voice_path, out_path, seed=0):
    """Narration + soft bed, sidechain-ducked, fades, anti-clip limiter."""
    info = sf.info(voice_path)
    bed_path = out_path + ".bed.wav"
    sf.write(bed_path, soft_bed(info.duration + 1.0, seed), SR)
    fade_out_start = max(0.0, info.duration - 1.0)
    filt = (
        f"[1:a]afade=t=in:d=1,afade=t=out:st={fade_out_start:.2f}:d=1[bed];"
        f"[bed][0:a]sidechaincompress=threshold={DUCK_THRESHOLD}:ratio=8:"
        "attack=20:release=300[ducked];"
        "[0:a][ducked]amix=inputs=2:duration=first:dropout_transition=0,"
        "alimiter=limit=0.95[a]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", voice_path,
                    "-i", bed_path, "-filter_complex", filt,
                    "-map", "[a]", "-c:a", "pcm_s16le", out_path],
                   check=True, capture_output=True, text=True, timeout=300)
    os.remove(bed_path)
    return out_path


def dress_reel_audio(voice_path, package_dir, scene_texts, seed=0,
                     scene_seconds=6.0):
    """Soft ducked bed + scene SFX. Returns (path, audio_info)."""
    info = {"bed": "soft-synth-pad-ducked", "sfx": []}
    if not voice_path or not os.path.exists(voice_path):
        return voice_path, info
    current = voice_path
    try:
        mixed = os.path.join(package_dir, "voice-bed.wav")
        current = mix_soft_bed(current, mixed, seed=seed)
    except Exception as exc:  # noqa: BLE001 - dressing is optional
        print("soft bed skipped:", repr(exc))
    try:
        from audio.select_audio import attributions, mix_sfx, select_sfx
        hist_path = os.path.join("state", "audio_history.json")
        history = []
        if os.path.exists(hist_path):
            history = json.load(open(hist_path)).get("recent", [])
        plan = select_sfx(scene_texts, history=history,
                          scene_seconds=scene_seconds)
        if plan:
            mixed = os.path.join(package_dir, "voice-sfx.wav")
            new = mix_sfx(current, plan, mixed)
            if new and os.path.exists(new):
                current = new
                info["sfx"] = plan
                info["sfx_attributions"] = attributions(plan)
                os.makedirs("state", exist_ok=True)
                recent = (history + [p["asset_id"] for p in plan])[-40:]
                json.dump({"recent": recent}, open(hist_path, "w"))
        print(f"reel sfx: {[p['asset_id'] for p in info['sfx']]}")
    except Exception as exc:  # noqa: BLE001
        print("sfx skipped:", repr(exc))
    return current, info
