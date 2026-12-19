"""Generate one @dataainews VIRAL BREAKING Reel (13:00/21:00 IST).

Every trigger = fresh scout (primary + viral RSS, curiosity score,
dedupe history + all packages, widen 48h->7d before reuse).
Writes published-viral/YYYY-MM-DD-<slot>/ and records the story.
Publishing: publish_instagram.py --kind reel --slot viral-13|viral-21
"""
import argparse, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.carousel_pipeline import (HISTORY_PATH, ist_today, load_history,
    package_story_links, record_used, save_history)
from src.news_fetcher import fetch_items
from src.viral_reel import SLOTS, generate_viral_package, select_viral_story

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--slot", choices=SLOTS, required=True)
    p.add_argument("--date", default=None)
    p.add_argument("--out-root", default="published-viral")
    p.add_argument("--fixture", default=None)
    p.add_argument("--force", action="store_true",
                   help="accepted; every trigger already pulls fresh")
    p.add_argument("--history", default=HISTORY_PATH)
    p.add_argument("--voice-file", default=None)
    p.add_argument("--keep-scenes", action="store_true")
    args = p.parse_args(argv)
    date_str = args.date or ist_today()
    if args.fixture:
        items = json.load(open(args.fixture, encoding="utf-8"))
    else:
        items = fetch_items(limit=60)
        items += fetch_items(config_path="config/viral_sources.yaml",
                             limit=60)
    history = load_history(args.history)
    links, titles = [], []
    for root in ("published", "published-reels", args.out_root):
        # viral packages live in <date>-<slot> dirs; metadata shape same
        if root == args.out_root and os.path.isdir(root):
            for name in sorted(os.listdir(root)):
                meta = Path(root) / name / "metadata.json"
                if meta.exists():
                    data = json.loads(meta.read_text(encoding="utf-8"))
                    for s in data.get("stories", []):
                        links += s.get("sources") or []
                        titles.append(s.get("subject", ""))
        else:
            l, t = package_story_links(root)
            links += l; titles += t
    story, info = select_viral_story(items, history, extra_links=links,
                                     extra_titles=titles)
    print(f"viral selection: {info}")
    if story is None:
        print("WARNING: no tech story scored; no package generated.")
        return 0
    package_dir, manifest = generate_viral_package(
        story, slot=args.slot, out_root=args.out_root,
        date_str=date_str, voice_path=args.voice_file,
        selection_info=info, keep_scenes=args.keep_scenes)
    record_used(history, [story], date_str, kind=args.slot)
    save_history(history, args.history)
    print(f"Generated {package_dir}: {manifest['label']} "
          f"{manifest['duration_seconds']}s QA {manifest['qa']}")
    print(f" - {story.get('source')}: {story.get('title')}")
    out = os.getenv("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(f"package_dir={package_dir}\n"
                     f"package_date={date_str}\nslot={args.slot}\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
