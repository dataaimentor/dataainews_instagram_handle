"""Original synth audio beds for the VIRAL BREAKING slot.

No copyrighted / trending audio is ever downloaded. Every bed is
synthesised in code (stdlib only) at render time, so it is ours to
publish with no licence or credit obligation; the caption still
notes "original synth audio" for transparency.

Modes:
- music: funny/creepy visual story -> music-only bed + big captions
- voiceover: complex story -> narration (bed mixed low underneath)
Borderline stories alternate by date+slot so the feed is not always
the same format.
"""
import hashlib
import math
import os
import random
import struct
import subprocess
import wave

SAMPLE_RATE = 22050
BED_STYLES = ("drums", "funny", "tense", "suspense")

_FUNNY = ("cat", "dog", "animal", "pet", "funny", "hilarious",
          "talking", "translate", "language", "dance", "singing",
          "meme", "joke", "laugh", "cute", "baby")
_CREEPY = ("creepy", "haunted", "ghost", "dream", "brain", "mind",
           "humanoid", "face", "lip", "clone", "alive", "conscious",
           "feelings", "emotion", "mirror", "secret", "hidden",
           "mystery", "strange", "weird", "bizarre")
_VISUAL = _FUNNY + _CREEPY + ("video", "demo", "watch", "voice",
                              "robot", "face", "camera", "live")
_SUSPENSE = ("copying", "copied", "deja vu", "déjà vu", "coincidence",
             "secretly", "exposed", "caught", "versus", " vs ", "rival",
             "identical", "same feature", "twice makes")
_COMPLEX = ("benchmark", "architecture", "infrastructure", "quantum",
            "algorithm", "researchers", "study", "model", "policy",
            "regulation", "chip", "semiconductor", "enterprise",
            "framework", "protocol", "dataset", "training", "billion",
            "million", "percent", "%", "announces", "launches")


def _hits(text, words):
    return sum(1 for w in words if w in text)


def choose_audio_mode(story, slot="viral-13", date_str=None):
    """Return {mode, bed, reason, visual, complexity}."""
    title = (story.get("title") or "").lower()
    text = title + " " + (story.get("summary") or "").lower()
    visual = 2 * _hits(title, _VISUAL) + _hits(text, _VISUAL)
    complexity = (_hits(text, _COMPLEX)
                  + (2 if len(story.get("summary") or "") > 420 else 0)
                  + (1 if len(title.split()) > 14 else 0))
    if _hits(text, _SUSPENSE) > 0:
        # Reference pattern: music-only suspense under a static
        # comparison graphic; original sparse plucks, never the
        # licensed track itself.
        bed = "suspense"
    elif _hits(text, _FUNNY) > _hits(text, _CREEPY):
        bed = "funny"
    elif _hits(text, _CREEPY) > 0:
        bed = "tense"
    else:
        bed = "drums"
    # Alternate borderline cases: 13:00 and 21:00 differ, and the
    # pattern flips next day, so neither slot is always one format.
    parity = 0
    if date_str:
        try:
            y, m, d = (int(x) for x in date_str.split("-"))
            parity = (y * 372 + m * 31 + d) % 2
        except Exception:
            parity = 0
    if slot == "viral-21":
        parity ^= 1
    if bed == "suspense" and complexity <= 6:
        mode, reason = "music", "suspense comparison, music-only"
    elif visual >= 4 and complexity <= 4:
        mode, reason = "music", "funny/creepy visual story"
    elif complexity >= 6 or visual <= 1:
        mode, reason = "voiceover", "complex story needs explanation"
    elif parity == 0:
        mode, reason = "music", "borderline, alternating to music"
    else:
        mode, reason = "voiceover", "borderline, alternating to voiceover"
    return {"mode": mode, "bed": bed, "reason": reason,
            "visual": visual, "complexity": complexity,
            "audio_credit": "Original synth audio bed (no copyrighted "
                            "or trending audio)"}


def _seed(story, bed):
    raw = (bed + "|" + (story.get("title") or "")).encode()
    return int(hashlib.sha256(raw).hexdigest()[:8], 16)


def synth_bed(bed, out_path, duration=21.0, seed=0):
    """Write a mono WAV bed: drums / funny / tense, all original."""
    if bed not in BED_STYLES:
        raise ValueError(f"bed must be one of {BED_STYLES}, got {bed}")
    rng = random.Random(seed)
    n = int(SAMPLE_RATE * duration)
    buf = [0.0] * n
    bpm = {"drums": 128, "funny": 132, "tense": 92, "suspense": 76}[bed] + rng.choice(
        (-4, 0, 4))
    beat = 60.0 / bpm
    root = rng.choice((110.0, 123.47, 130.81, 146.83))  # A2..D3

    def add(start, dur, fn, gain):
        i0 = int(start * SAMPLE_RATE)
        for i in range(int(dur * SAMPLE_RATE)):
            j = i0 + i
            if 0 <= j < n:
                buf[j] += gain * fn(i / SAMPLE_RATE)

    def kick(t):
        f = 130 * math.exp(-t * 18) + 42
        return math.sin(2 * math.pi * f * t) * math.exp(-t * 9)

    def hat(t):
        return (rng.random() * 2 - 1) * math.exp(-t * 90)

    def snare(t):
        return ((rng.random() * 2 - 1) * 0.7
                + math.sin(2 * math.pi * 190 * t) * 0.3) * math.exp(-t * 22)

    def tone(freq, wave_kind="sine"):
        def fn(t):
            phase = 2 * math.pi * freq * t
            v = math.sin(phase)
            if wave_kind == "square":
                v = 0.6 * (1 if v >= 0 else -1) + 0.4 * v
            return v * min(1.0, t * 40) * math.exp(-t * 3.2)
        return fn

    steps = int(duration / (beat / 2))  # eighth notes
    scale = [0, 3, 5, 7, 10, 12] if bed in ("tense", "suspense") else [0, 2, 4, 7, 9, 12]
    for s in range(steps):
        t = s * beat / 2
        bar_pos = s % 8
        if bed in ("drums", "funny"):
            if bar_pos in (0, 4):
                add(t, 0.32, kick, 0.95)
            if bar_pos in (2, 6):
                add(t, 0.22, snare, 0.55)
            add(t, 0.06, hat, 0.20 if bar_pos % 2 else 0.10)
        elif bed == "suspense":  # sparse tick + low pulse, lots of air
            if bar_pos in (0, 4):
                add(t, 0.45, kick, 0.55)
            add(t, 0.03, hat, 0.07)  # quiet clock tick
        else:  # tense: heartbeat pulse, sparse hats
            if bar_pos in (0, 1, 4):
                add(t, 0.4, kick, 0.8)
            if bar_pos == 6:
                add(t, 0.08, hat, 0.12)
        if s % 2 == 0:  # bass / arp note each beat
            semi = scale[(s // 2 + rng.choice((0, 0, 1))) % len(scale)]
            freq = root * (2 ** (semi / 12))
            if bed == "funny":
                add(t, beat * 0.9, tone(freq * 2, "square"), 0.30)
                if bar_pos == 6:  # little boing slide up
                    add(t, 0.28,
                        lambda tt: math.sin(2 * math.pi *
                                            (300 + 700 * tt) * tt)
                        * math.exp(-tt * 6), 0.25)
            elif bed == "suspense":
                # Original sparse plucked minor notes (two per bar),
                # long decay, no borrowed melody.
                if bar_pos in (0, 4):
                    add(t, beat * 2.2, tone(freq * 4), 0.34)
                    add(t, beat * 2.2, tone(freq * 8), 0.08)
            elif bed == "tense":
                add(t, beat * 1.8, tone(freq), 0.42)
                add(t, beat * 1.8, tone(freq * 1.189), 0.16)  # minor 3rd
            else:
                add(t, beat * 0.9, tone(freq), 0.45)
    # Fade in/out, normalise below clipping.
    fade = int(0.25 * SAMPLE_RATE)
    peak = max(1e-6, max(abs(x) for x in buf))
    gain = 0.82 / peak
    frames = bytearray()
    for i, x in enumerate(buf):
        env = min(1.0, i / fade, (n - i) / fade)
        v = max(-1.0, min(1.0, x * gain * env))
        frames += struct.pack("<h", int(v * 32767))
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(frames))
    return out_path


def make_bed(story, bed, outdir, duration=21.0):
    return synth_bed(bed, os.path.join(outdir, f"bed-{bed}.wav"),
                     duration=duration, seed=_seed(story, bed))


def mix_under_voice(voice_path, bed_path, out_path):
    """Voiceover on top, bed ducked low underneath (ffmpeg amix)."""
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", voice_path,
           "-stream_loop", "-1", "-i", bed_path,
           "-filter_complex",
           "[1:a]volume=0.10,afade=t=in:d=0.5[bed];[0:a][bed]amix=inputs=2:"
           "duration=first:dropout_transition=0,alimiter=limit=0.95[a]",
           "-map", "[a]", "-c:a", "pcm_s16le", out_path]
    subprocess.run(cmd, check=True)
    return out_path
