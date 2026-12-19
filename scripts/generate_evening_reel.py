"""Generate today's @dataainews Evening Brief Reel package (IST).

Every trigger = fresh pull (dedupe history + carousel/reel
packages incl. same-day; widen 72h->96h->5d->7d before reuse).
Writes published-reels/YYYY-MM-DD/ and records used stories.
Publishing separate: publish_instagram.py --kind reel (18:00 IST).
"""
import argparse, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.carousel_pipeline import (HISTORY_PATH, STORIES_PER_POST, ist_today,
    load_history, package_story_links, record_used, save_history,
    select_fresh_stories)
from src.evening_reel import generate_evening_package
from src.news_fetcher import fetch_items

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--date", default=None)
    p.add_argument("--out-root", default="published-reels")
    p.add_argument("--fixture", default=None)
    p.add_argument("--force", action="store_true",
                   help="accepted; every trigger already pulls fresh")
    p.add_argument("--history", default=HISTORY_PATH)
    p.add_argument("--voice-file", default=None)
    p.add_argument("--keep-scenes", action="store_true")
    args = p.parse_args(argv)
    date_str = args.date or ist_today()
    items = (json.load(open(args.fixture, encoding="utf-8"))
             if args.fixture else fetch_items(limit=60))
    history = load_history(args.history)
    links, titles = [], []
    for root in ("published", args.out_root):
        l, t = package_story_links(root)
        links += l; titles += t
    # Reference stories are concrete events, never newsletters/digests.
    items = [it for it in items if not any(k in
             (it.get("title") or "").lower() for k in
             ("the download", "newsletter", "roundup", "digest",
              "week in review", "daily brief:"))]
    stories, info = select_fresh_stories(
        items, history, extra_links=links, extra_titles=titles,
        limit=STORIES_PER_POST)
    print(f"fresh selection: {info}")
    if len(stories) < STORIES_PER_POST:
        print(f"WARNING: only {len(stories)} stories after widening; "
              "no package generated.")
        return 0
    package_dir, manifest = generate_evening_package(
        stories, out_root=args.out_root, date_str=date_str,
        voice_path=args.voice_file, selection_info=info,
        keep_scenes=args.keep_scenes)
    record_used(history, stories, date_str, kind="reel")
    save_history(history, args.history)
    print(f"Generated {package_dir}: {manifest['duration_seconds']}s, "
          f"{len(stories)} stories, QA {manifest['qa']}")
    for s in stories:
        print(f" - {s.get('source')}: {s.get('title')}")
    out = os.getenv("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(f"package_dir={package_dir}\npackage_date={date_str}\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
