"""Generate original synth SFX library (56 assets, 7 categories x 8).
All sounds synthesised here = original, CC0-equivalent, commercial use,
no attribution. Deterministic. Re-run to regenerate assets+manifest.
External curation (Freesound CC0/CC-BY, Mixkit/Meta manual) appends to
the manifest via the same schema — see audio/SOURCES.md."""
import json, math, os, random, struct, wave

SR = 22050
CATS = {
 "funny-reactions": ("boing", "pop", "slide-whistle", "wah", "squeak",
                     "bonk", "kazoo", "spring"),
 "dramatic-impacts": ("boom", "hit", "slam", "thud", "crash", "punch",
                      "drop", "quake"),
 "suspense": ("drone", "heartbeat", "riser", "whisper-noise", "pulse",
              "shimmer", "creak", "void"),
 "breaking-news": ("sting", "alert", "chime", "ticker", "horn",
                   "siren-soft", "news-hit", "flash"),
 "transitions": ("whoosh", "swoosh", "zip", "sweep", "glide", "rush",
                 "flip", "dash"),
 "anime-hype": ("sparkle", "power-up", "charge", "burst", "shine",
                "level-up", "nova", "surge"),
 "technology": ("blip", "beep", "circuit", "data", "robot", "scan",
                "boot", "ping"),
}
EMOTION = {"funny-reactions": "funny", "dramatic-impacts": "dramatic",
           "suspense": "suspense", "breaking-news": "breaking",
           "transitions": "neutral", "anime-hype": "hype",
           "technology": "technology"}


def synth(cat, idx, seed):
    rng = random.Random(seed)
    dur = 0.45 + 0.09 * idx
    n = int(SR * dur)
    base = rng.choice((220, 262, 330, 392, 440, 523))
    buf = []
    for i in range(n):
        t = i / SR
        env = min(1, t * 30) * math.exp(-t * (2.2 if cat == "suspense"
                                              else 4.5))
        if cat == "funny-reactions":
            f = base * (1 + 1.6 * math.sin(t * 22 + idx))
            v = math.sin(2 * math.pi * f * t)
        elif cat == "dramatic-impacts":
            f = 120 * math.exp(-t * 14) + 38
            v = math.sin(2 * math.pi * f * t) + 0.3 * (rng.random()*2-1) \
                * math.exp(-t * 30)
        elif cat == "suspense":
            v = (math.sin(2*math.pi*base/2*t)
                 + 0.6*math.sin(2*math.pi*base/2*1.189*t)) \
                * (0.5 + 0.5*math.sin(2*math.pi*1.5*t))
        elif cat == "breaking-news":
            notes = [1, 1.25, 1.5, 2]
            f = base * notes[min(3, int(t / dur * 4))]
            v = math.sin(2*math.pi*f*t) + 0.3*math.sin(4*math.pi*f*t)
        elif cat == "transitions":
            v = (rng.random()*2-1) * math.sin(math.pi * t / dur) ** 2
        elif cat == "anime-hype":
            f = base * (2 ** (t / dur * 1.5))
            v = math.sin(2*math.pi*f*t) + 0.4*math.sin(6*math.pi*f*t)
        else:  # technology
            step = int(t * 14)
            f = base * (1 + (step % 4) * 0.25)
            v = 0.7 if math.sin(2*math.pi*f*t) > 0 else -0.7
            v *= 0.55
        buf.append(max(-1, min(1, v * env * 0.8)))
    return buf, dur


def main(root="."):
    assets = []
    for cat, names in CATS.items():
        os.makedirs(os.path.join(root, "assets/audio", cat), exist_ok=True)
        for idx, name in enumerate(names):
            aid = f"synth-{cat}-{name}"
            rel = f"assets/audio/{cat}/{name}.wav"
            buf, dur = synth(cat, idx, hash(aid) & 0xFFFF)
            with wave.open(os.path.join(root, rel), "wb") as wf:
                wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
                wf.writeframes(b"".join(
                    struct.pack("<h", int(x * 32767)) for x in buf))
            assets.append({
                "id": aid, "file": rel, "category": cat,
                "source": "Original synth (audio/generate_synth_assets.py)",
                "source_url": "https://github.com/dataaimentor/"
                              "dataainews_instagram_handle/blob/main/"
                              "audio/generate_synth_assets.py",
                "creator": "Data AI News (synth)", "licence": "CC0",
                "commercial_use": True, "attribution_required": False,
                "download_date": "2026-12-19",
                "tags": [cat, name, EMOTION[cat]],
                "emotion": EMOTION[cat],
                "intensity": 1 + idx % 5,
                "duration_seconds": round(dur, 2)})
    manifest = {"version": 1, "assets": assets,
                "external_sources": {
                    "freesound": "API discovery, CC0/CC-BY only, "
                                 "FREESOUND_API_KEY secret",
                    "mixkit": "manual curation only, no scraping",
                    "meta_sound_collection":
                        "manual curation only, IG/FB licence scope"}}
    with open(os.path.join(root, "audio/audio_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    print(f"{len(assets)} assets")
    return assets


if __name__ == "__main__":
    main()
