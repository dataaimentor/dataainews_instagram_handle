"""Evening music video-slide carousel (separate from morning flow).

Morning ~09:00 IST photo carousel (published/<date>/) is untouched.
Evening package in published-music/<date>/: fresh stories, same locked
slide design, each JPG rendered to a ~5s 1080x1350 MP4 with music
from the 40-track original library (src/music_library.py: 20 acoustic
guitar/piano hype + 20 DJ/high-bass, procedural synth CC0, generated
on demand, date rotation with anti-repeat). One track sliced into
sequential per-slide segments. IG only, guard "<date>:carousel-music".
"""
import json
import os
import subprocess

from src.instagram_publisher import (RAW_BASE, STATE_PATH, GraphPublisher,
                                     load_publish_state, save_publish_state,
                                     verify_media_urls)
from src.music_library import (load_music_history, record_track,
                               select_track, synth_track_wav)

OUT_ROOT = "published-music"
SLIDE_SECONDS = 5.0


def ffmpeg_slide_cmd(jpg, track_wav, start, out_mp4):
    frames = int(SLIDE_SECONDS * 30)
    vf = ("scale=2160:2700,"
          f"zoompan=z='1+0.05*on/{frames}':x='iw/2-(iw/zoom/2)':"
          f"y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1350:fps=30,"
          "format=yuv420p")
    af = (f"atrim=start={start}:end={start + SLIDE_SECONDS},"
          "asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.25,"
          f"afade=t=out:st={SLIDE_SECONDS - 0.35}:d=0.35,volume=1.0")
    return ["ffmpeg", "-y", "-loop", "1", "-i", jpg, "-i", track_wav,
            "-vf", vf, "-af", af, "-t", str(SLIDE_SECONDS),
            "-c:v", "libx264", "-crf", "23", "-preset", "medium",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
            out_mp4]


def render_video_slides(package_dir, date_str, runner=subprocess.run,
                        track=None, history_path=None):
    jpgs = sorted(f for f in os.listdir(package_dir) if f.endswith(".jpg"))
    if len(jpgs) != 10:
        raise ValueError(f"expected 10 slides in {package_dir}, "
                         f"found {len(jpgs)}")
    if track is None:
        history = load_music_history(history_path) if history_path \
            else load_music_history()
        # Anti-repeat survives even if state/music_history.json was not
        # committed: recent package metadata records the track used.
        if os.path.isdir(OUT_ROOT):
            for day in sorted(os.listdir(OUT_ROOT)):
                meta_file = os.path.join(OUT_ROOT, day, "metadata.json")
                if day in history or not os.path.exists(meta_file):
                    continue
                try:
                    with open(meta_file, encoding="utf-8") as fh:
                        music = json.load(fh).get("music", {})
                    if music.get("track_id"):
                        history[day] = {"track_id": music["track_id"]}
                except (OSError, ValueError):
                    pass
        track = select_track(date_str, history)
    track_wav = os.path.join(package_dir, "_music-track.wav")
    info = synth_track_wav(track_wav, track, SLIDE_SECONDS * len(jpgs))
    mp4s = []
    try:
        for idx, jpg in enumerate(jpgs):
            mp4 = jpg[:-4] + ".mp4"
            cmd = ffmpeg_slide_cmd(os.path.join(package_dir, jpg),
                                   track_wav, idx * SLIDE_SECONDS,
                                   os.path.join(package_dir, mp4))
            result = runner(cmd, capture_output=True, text=True)
            if getattr(result, "returncode", 0) != 0:
                raise RuntimeError(
                    f"ffmpeg failed for {jpg}: "
                    f"{(getattr(result, 'stderr', '') or '')[-500:]}")
            mp4s.append(mp4)
    finally:
        if os.path.exists(track_wav):
            os.remove(track_wav)
    if history_path:
        record_track(date_str, track, history_path)
    else:
        record_track(date_str, track)
    meta_path = os.path.join(package_dir, "metadata.json")
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as fh:
            meta = json.load(fh)
        meta["music"] = {
            **info, "slide_seconds": SLIDE_SECONDS, "video_slides": mp4s,
            "library": "40 original tracks (20 acoustic + 20 DJ)",
            "note": "Sequential segments of one track; audio restarts "
                    "per slide in Instagram."}
        with open(meta_path, "w", encoding="utf-8") as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    print(f"music track: {info['name']} ({info['category']}, "
          f"{info['bpm']} BPM)")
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
