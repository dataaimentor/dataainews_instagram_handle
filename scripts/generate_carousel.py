"""Generate today's Data AI News carousel package (IST date).

Idempotent: if published/<date>/ already exists, skip unless --force.
History dedupe: story links in state/history.json never repeat.
No fresh stories -> exit 0 with a warning and no package (never pad).
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.carousel_pipeline import (HISTORY_PATH, MAX_STORIES, filter_unused,
                                   generate_package, ist_today, load_history,
                                   record_used, save_history)
from src.news_fetcher import fetch_items
from src.news_ranker import rank_items


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default=None, help="YYYY-MM-DD (IST); default today IST")
    parser.add_argument("--out-root", default="published")
    parser.add_argument("--fixture", default=None,
                        help="JSON file of story dicts instead of live RSS")
    parser.add_argument("--force", action="store_true",
                        help="regenerate even if today's package exists")
    parser.add_argument("--history", default=HISTORY_PATH)
    args = parser.parse_args(argv)

    date_str = args.date or ist_today()
    package_dir = os.path.join(args.out_root, date_str)
    if os.path.exists(os.path.join(package_dir, "manifest.json")) and not args.force:
        print(f"SKIP: package already exists for {date_str}: {package_dir}")
        return 0

    if args.fixture:
        items = json.load(open(args.fixture, encoding="utf-8"))
    else:
        items = fetch_items()
    history = load_history(args.history)
    ranked = rank_items(items, limit=MAX_STORIES * 4,
                        exclude_links=history.get("used_links", []))
    stories = filter_unused(ranked, history)[:MAX_STORIES]
    if not stories:
        print("WARNING: no fresh, unused stories found; no package generated. "
              "Failing closed rather than padding with stale stories.")
        return 0

    package_dir, manifest = generate_package(stories, out_root=args.out_root,
                                             date_str=date_str)
    record_used(history, stories, date_str, kind="carousel")
    save_history(history, args.history)
    print(f"Generated {package_dir}: {manifest['slide_count']} slides, "
          f"{len(stories)} stories")
    for story in stories:
        print(f" - {story.get('source')}: {story.get('title')}")
    output_path = os.getenv("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as fh:
            fh.write(f"package_dir={package_dir}\n")
            fh.write(f"package_date={date_str}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
