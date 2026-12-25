"""40-track original music library for the evening music carousel.

All audio is procedural synthesis written for this repo: no samples,
no copyrighted material, CC0 by construction. Tracks are generated on
demand in the workflow (no large WAVs committed); this module is the
manifest + generator. 20 acoustic (plucked guitar-like arpeggios and
piano-like chords, upbeat/hype) + 20 DJ/electronic (kick, hats, bass
pulse, builds/drops, high energy). Mastered loud (~-14 LUFS target
via RMS normalisation) with a soft limiter, never clipping.
"""
import hashlib
import json
import math
import os
import struct
import wave
from datetime import date, timedelta

SR = 44100
HISTORY_PATH = os.path.join("state", "music_history.json")
ANTI_REPEAT_DAYS = 14

# name, category, bpm, root_hz, mode(0=major,1=minor), style seed
_ACOUSTIC = [
    ("Sunrise Strum", 112, 261.63, 0), ("Coffeehouse Rush", 118, 293.66, 0),
    ("Golden Hour Picking", 104, 246.94, 0), ("Piano Sprint", 122, 261.63, 0),
    ("Market Morning", 116, 329.63, 0), ("Uplift Arpeggio", 120, 220.00, 1),
    ("Campus Drive", 124, 293.66, 0), ("Folk Hype", 128, 196.00, 0),
    ("Ivory Run", 126, 349.23, 0), ("Acoustic Ignition", 130, 220.00, 0),
    ("Weekend Wheels", 114, 261.63, 0), ("Bright Strings", 119, 329.63, 1),
    ("Piano Pop Pulse", 121, 392.00, 0), ("Trailhead", 108, 196.00, 0),
    ("City Acoustic", 117, 246.94, 1), ("Happy Circuit", 123, 293.66, 0),
    ("Guitar Momentum", 127, 164.81, 1), ("Keys To The Day", 115, 311.13, 0),
    ("Festival Picking", 132, 220.00, 0), ("Encore Piano", 125, 261.63, 1),
]
_DJ = [
    ("Bassline Ignition", 126, 55.00, 1), ("Neon Drop", 128, 49.00, 1),
    ("Scroll Stopper", 130, 58.27, 1), ("Club Circuit", 124, 55.00, 0),
    ("Subwoofer Sprint", 132, 46.25, 1), ("Laser Groove", 127, 61.74, 1),
    ("Midnight Bass", 122, 43.65, 1), ("Hype Machine", 135, 55.00, 0),
    ("Electro Surge", 129, 65.41, 1), ("Warehouse Pulse", 126, 49.00, 0),
    ("Drop The News", 131, 58.27, 0), ("Turbo Beat", 138, 55.00, 1),
    ("Synthwave Rush", 118, 65.41, 1), ("Big Room Signal", 128, 46.25, 0),
    ("Kick Drum City", 125, 51.91, 1), ("Voltage", 133, 61.74, 0),
    ("Night Drive DJ", 121, 49.00, 1), ("Bassquake", 136, 41.20, 1),
    ("Festival Mainstage", 130, 55.00, 0), ("Final Drop", 134, 58.27, 1),
]


def _tracks():
    out = []
    for i, (name, bpm, root, mode) in enumerate(_ACOUSTIC):
        out.append({"id": f"acoustic-{i+1:02d}", "name": name,
                    "category": "acoustic",
                    "instrument": "guitar" if i % 2 == 0 else "piano",
                    "bpm": bpm, "root_hz": root, "minor": bool(mode),
                    "energy": 0.65 + (i % 5) * 0.07, "seed": 1000 + i})
    for i, (name, bpm, root, mode) in enumerate(_DJ):
        out.append({"id": f"dj-{i+1:02d}", "name": name,
                    "category": "dj", "instrument": "electronic",
                    "bpm": bpm, "root_hz": root, "minor": bool(mode),
                    "energy": 0.85 + (i % 4) * 0.05, "seed": 2000 + i})
    return out


TRACKS = _tracks()
TRACK_BY_ID = {t["id"]: t for t in TRACKS}


def manifest():
    return {"kind": "original_procedural_synth_cc0", "count": len(TRACKS),
            "acoustic": sum(t["category"] == "acoustic" for t in TRACKS),
            "dj": sum(t["category"] == "dj" for t in TRACKS),
            "tracks": TRACKS}


def load_music_history(path=HISTORY_PATH):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def select_track(date_str, history=None):
    """Deterministic by date, anti-repeat vs last ANTI_REPEAT_DAYS.

    Alternates category by day parity so acoustic/DJ both get heard;
    walks forward from the hashed index until not recently used.
    """
    history = history or {}
    recent = set()
    try:
        day = date.fromisoformat(date_str)
    except ValueError:
        day = date.today()
    for back in range(1, ANTI_REPEAT_DAYS + 1):
        entry = history.get((day - timedelta(days=back)).isoformat())
        if isinstance(entry, dict):
            recent.add(entry.get("track_id"))
        elif entry:
            recent.add(entry)
    want = "acoustic" if day.toordinal() % 2 == 0 else "dj"
    pool = [t for t in TRACKS if t["category"] == want]
    start = int(hashlib.sha256(date_str.encode()).hexdigest()[:8], 16)
    for step in range(len(pool)):
        track = pool[(start + step) % len(pool)]
        if track["id"] not in recent:
            return track
    return pool[start % len(pool)]


def record_track(date_str, track, path=HISTORY_PATH):
    history = load_music_history(path)
    history[date_str] = {"track_id": track["id"], "name": track["name"],
                         "category": track["category"]}
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(history, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    return history


def _scale(root, minor):
    steps = [0, 2, 3, 5, 7, 8, 10, 12] if minor else [0, 2, 4, 5, 7, 9, 11, 12]
    return [root * (2 ** (s / 12)) for s in steps]


def _chords(root, minor):
    # I-V-vi-IV (major) / i-VI-III-VII (minor) roots as semitone offsets
    offs = [0, 8, 3, 10] if minor else [0, 7, 9, 5]
    third = 3 if minor else 4
    chords = []
    for j, off in enumerate(offs):
        base = root * (2 ** (off / 12))
        t = third if j in (0, 2) else (4 if minor else 3)
        chords.append([base, base * 2 ** (t / 12), base * 2 ** (7 / 12)])
    return chords


def _noise(i, seed):
    x = math.sin(i * 127.1 + seed * 311.7) * 43758.5453
    return (x - math.floor(x)) * 2 - 1


def render_samples(track, seconds):
    """Return list of floats in [-1, 1], loud-mastered, no clipping."""
    n = int(SR * seconds)
    beat = 60.0 / track["bpm"]
    bar = beat * 4
    chords = _chords(track["root_hz"] * (2 if track["category"] == "acoustic"
                                         else 4), track["minor"])
    scale = _scale(track["root_hz"] * 4, track["minor"])
    seed = track["seed"]
    out = [0.0] * n
    for i in range(n):
        t = i / SR
        bar_idx = int(t / bar)
        chord = chords[bar_idx % 4]
        bt = t % beat
        v = 0.0
        if track["category"] == "acoustic":
            # 8th-note arpeggio, pluck/piano decay + chord pad + soft kick
            step = beat / 2
            s_idx = int(t / step)
            pt = t - s_idx * step
            pattern = [0, 1, 2, 1, 2, 1, 0, 1]
            f = chord[pattern[s_idx % 8]] * 2
            decay = 9 if track["instrument"] == "guitar" else 5
            v += math.sin(2 * math.pi * f * t) * math.exp(-pt * decay) * 0.42
            v += math.sin(4 * math.pi * f * t) * math.exp(-pt * decay * 1.6) * 0.14
            # melody hook every bar
            m_idx = int(t / beat)
            mt = t - m_idx * beat
            mf = scale[(seed + m_idx * 3) % len(scale)]
            v += math.sin(2 * math.pi * mf * t) * math.exp(-mt * 4) * 0.20
            v += sum(math.sin(2 * math.pi * cf * t) for cf in chord) / 3 * 0.10
            if int(t / beat) % 2 == 0:
                v += math.sin(2 * math.pi * 70 * t) * math.exp(-bt * 14) * 0.22
            ht = t % (beat / 2)
            v += _noise(i, seed) * math.exp(-ht * 60) * 0.035
        else:
            # four-on-floor kick, offbeat hats, driving bass, synth stab,
            # build in first bar of each 4, drop after
            drop = 1.0 if bar_idx % 4 else 0.75 + 0.25 * ((t % bar) / bar)
            v += math.sin(2 * math.pi * (120 - 70 * min(bt * 6, 1)) * t) \
                * math.exp(-bt * 11) * 0.85 * drop
            ht = (t + beat / 2) % beat
            v += _noise(i, seed) * math.exp(-ht * 45) * 0.16
            step = beat / 2
            s_idx = int(t / step)
            pt = t - s_idx * step
            bass_f = chord[0] / 2
            v += math.sin(2 * math.pi * bass_f * t) * math.exp(-pt * 5) * 0.62 * drop
            v += math.sin(4 * math.pi * bass_f * t) * math.exp(-pt * 8) * 0.18
            if s_idx % 4 == 2:
                v += sum(math.sin(2 * math.pi * cf * 2 * t)
                         for cf in chord) / 3 * math.exp(-pt * 7) * 0.34 * drop
            m_idx = int(t / beat)
            mt = t - m_idx * beat
            mf = scale[(seed + m_idx * 2) % len(scale)] * 2
            v += math.sin(2 * math.pi * mf * t) * math.exp(-mt * 6) * 0.13 * drop
        v *= track["energy"]
        v *= min(t / 0.25, 1.0) * min(max(seconds - t, 0) / 0.5, 1.0)
        out[i] = v
    # Loud master: RMS-normalise to ~-14 dBFS RMS, soft-limit peaks.
    rms = math.sqrt(sum(v * v for v in out) / max(n, 1)) or 1.0
    gain = min(0.20 / rms, 4.0)
    mastered = []
    for v in out:
        x = v * gain
        mastered.append(math.tanh(x * 1.15) * 0.94)  # limiter, <0.94 peak
    return mastered


def synth_track_wav(path, track, seconds):
    samples = render_samples(track, seconds)
    frames = bytearray()
    for v in samples:
        frames += struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(bytes(frames))
    return {"track_id": track["id"], "name": track["name"],
            "category": track["category"], "instrument": track["instrument"],
            "bpm": track["bpm"], "kind": "original_procedural_synth_cc0"}
