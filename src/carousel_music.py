"""Evening music video-slide carousel (separate from morning flow).

Morning ~09:00 IST photo carousel (published/<date>/) is untouched.
This module builds the evening package in published-music/<date>/:
fresh stories (deduped vs history + morning + evening packages),
same locked slide design, each JPG rendered to a ~5s 1080x1350 MP4
with an original synth soft-news bed baked in (CC0 by construction,
no samples / copyrighted audio). Music is one continuous track sliced
into sequential per-slide segments, so swiping approximates one song
(audio still restarts per slide in Instagram; feed autoplay is muted
until tap). Published to Instagram only, guard "<date>:carousel-music",
never the morning "<date>:carousel" guard, no crosspost.
"""
import hashlib
import json
import math
import os
import struct
import subprocess
import wave

from src.instagram_publisher import (RAW_BASE, STATE_PATH, GraphPublisher,
                                     load_publish_state, save_publish_state,
                                     verify_media_urls)

OUT_ROOT = "published-music"
SLIDE_SECONDS = 5.0
SR = 44100
PROGRESSIONS = [
    [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63],
     [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]],
    [[196.0, 246.94, 293.66], [164.81, 196.0, 246.94],
     [261.63, 329.63, 392.0], [220.0, 261.63, 329.63]],
    [[174.61, 220.0, 261.63], [196.0, 246.94, 293.66],
     [220.0, 261.63, 329.63], [164.81, 196.0, 246.94]],
    [[146.83, 174.61, 220.0], [196.0, 246.94, 293.66],
     [174.61, 220.0, 261.63], [220.0, 261.63, 329.63]],
]


def variation_for_date(date_str):
    digest = int(hashlib.sha256(date_str.encode()).hexdigest()[:8], 16)
    return {"progression": digest % len(PROGRESSIONS),
            "tempo_step": 0.34 + (digest % 5) * 0.03}


def synth_track_wav(path, date_str, seconds):
    var = variation_for_date(date_str)
    chords = PROGRESSIONS[var["progression"]]
    step = var["tempo_step"]
    seg_len = SLIDE_SECONDS / 2
    n = int(SR * seconds)
    frames = bytearray()
    for i in range(n):
        t = i / SR
        seg = int(t / seg_len) % len(chords)
        local = t - int(t / seg_len) * seg_len
        fade = min(local / 0.4, 1.0) * min((seg_len - local) / 0.4, 1.0)
        v = sum(math.sin(2 * math.pi * f * t)
                for f in chords[seg]) / 3 * 0.16 * fade
        s_idx = int(t / step)
        pt = t - s_idx * step
        pf = chords[seg][s_idx % 3] * 2
        v += math.sin(2 * math.pi * pf * t) * math.exp(-pt * 6) * 0.10
        bt = t % (step * 2)
        v += math.sin(2 * math.pi * 55 * t) * math.exp(-bt * 18) * 0.08
        v *= min(t / 0.3, 1.0) * min((seconds - t) / 0.6, 1.0)
        v = max(-0.85, min(0.85, v))
        frames += struct.pack("<h", int(v * 32767))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(bytes(frames))
    return var


def ffmpeg_slide_cmd(jpg, track_wav, start, out_mp4):
    frames = int(SLIDE_SECONDS * 30)
    vf = ("scale=2160:2700,"
          f"zoompan=z='1+0.05*on/{frames}':x='iw/2-(iw/zoom/2)':"
          f"y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1350:fps=30,"
          "format=yuv420p")
    af = (f"atrim=start={start}:end={start + SLIDE_SECONDS},"
          "asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.25,"
          f"afade=t=out:st={SLIDE_SECONDS - 0.35}:d=0.35,volume=0.9")
    return ["ffmpeg", "-y", "-loop", "1", "-i", jpg, "-i", track_wav,
            "-vf", vf, "-af", af, "-t", str(SLIDE_SECONDS),
            "-c:v", "libx264", "-crf", "23", "-preset", "medium",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
            out_mp4]


def render_video_slides(package_dir, date_str, runner=subprocess.run):
    jpgs = sorted(f for f in os.listdir(package_dir) if f.endswith(".jpg"))
    if len(jpgs) != 10:
        raise ValueError(f"expected 10 slides in {package_dir}, "
                         f"found {len(jpgs)}")
    track = os.path.join(package_dir, "_music-track.wav")
    var = synth_track_wav(track, date_str, SLIDE_SECONDS * len(jpgs))
    mp4s = []
    try:
        for idx, jpg in enumerate(jpgs):
            mp4 = jpg[:-4] + ".mp4"
            cmd = ffmpeg_slide_cmd(os.path.join(package_dir, jpg), track,
                                   idx * SLIDE_SECONDS,
                                   os.path.join(package_dir, mp4))
            result = runner(cmd, capture_output=True, text=True)
            if getattr(result, "returncode", 0) != 0:
                raise RuntimeError(
                    f"ffmpeg failed for {jpg}: "
                    f"{(getattr(result, 'stderr', '') or '')[-500:]}")
            mp4s.append(mp4)
    finally:
        if os.path.exists(track):
            os.remove(track)
    meta_path = os.path.join(package_dir, "metadata.json")
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as fh:
            meta = json.load(fh)
        meta["music"] = {
            "kind": "original_synth_cc0", "slide_seconds": SLIDE_SECONDS,
            "video_slides": mp4s, "variation": var,
            "note": "Sequential segments of one synth track; audio "
                    "restarts per slide in Instagram."}
        with open(meta_path, "w", encoding="utf-8") as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    return mp4s


def music_media_urls(date_str, mp4_names, raw_base=None):
    base = raw_base or os.getenv("RAW_BASE_URL") or RAW_BASE
    return [f"{base.rstrip('/')}/{OUT_ROOT}/{date_str}/{n}"
            for n in mp4_names]


def build_video_carousel_payloads(video_urls, caption):
    if not (2 <= len(video_urls) <= 10):
        raise ValueError("Carousel needs 2..10 videos")
    return {
        "kind": "carousel-music",
        "children": [{"media_type": "VIDEO", "video_url": url,
                      "is_carousel_item": "true"} for url in video_urls],
        "parent": {"media_type": "CAROUSEL", "caption": caption,
                   "children": "<child-container-ids,comma-joined>"},
        "publish": {"creation_id": "<parent-container-id>"},
    }


def publish_music_carousel(date_str, caption, video_urls, dry_run=True,
                           state_path=STATE_PATH, publisher=None,
                           verifier=None):
    key = f"{date_str}:carousel-music"
    state = load_publish_state(state_path)
    record = state.get("published", {}).get(key)
    if record:
        return {"status": "already_published", "key": key, **record}
    payloads = build_video_carousel_payloads(video_urls, caption)
    if dry_run:
        return {"status": "dry_run", "key": key, "payloads": payloads}
    if os.getenv("AUTO_PUBLISH", "").lower() != "true":
        return {"status": "skipped_auto_publish_off", "key": key}
    unverified = verify_media_urls(
        video_urls, **({"verifier": verifier} if verifier else {}))
    if unverified:
        return {"status": "media_url_unverified", "key": key,
                "unverified": unverified}
    publisher = publisher or GraphPublisher(
        os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"])
    child_ids = [publisher.create_container(p)
                 for p in payloads["children"]]
    for child_id in child_ids:
        publisher.wait_until_finished(child_id, attempts=30, delay=10)
    parent_id = publisher.create_container({
        "media_type": "CAROUSEL", "caption": caption,
        "children": ",".join(child_ids)})
    publisher.wait_until_finished(parent_id, attempts=24, delay=5)
    media_id, permalink = publisher.publish_container(
        parent_id, caption=caption)
    record = {"media_id": media_id, "permalink": permalink,
              "kind": "carousel-music"}
    state.setdefault("published", {})[key] = record
    save_publish_state(state, state_path)
    return {"status": "published", "key": key, **record}
