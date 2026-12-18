"""Generate today's @dataainews carousel package (IST date).

Existing-post format: 10 slides (cover + 8 stories + CTA), 2160x2700,
hand-drawn Caveat+Kalam. Idempotent per date; dedupe vs state/history.json;
stories from the last 72h via RSS ranker. Fewer than 8 fresh stories ->
exit 0 with a warning and no package (never pad).
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.carousel_pipeline import (HISTORY_PATH, STORIES_PER_POST,
                                   filter_unused, generate_package, ist_today,
                                   load_history, record_used, save_history)
from src.news_fetcher import fetch_items
from src.news_ranker import rank_items


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default=None, help="YYYY-MM-DD (IST)")
    parser.add_argument("--out-root", default="published")
    parser.add_argument("--fixture", default=None,
                        help="JSON file of story dicts instead of live RSS")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--history", default=HISTORY_PATH)
    args = parser.parse_args(argv)

    date_str = args.date or ist_today()
    package_dir = os.path.join(args.out_root, date_str)
    if os.path.exists(os.path.join(package_dir, "metadata.json")) and not args.force:
        print(f"SKIP: package already exists for {date_str}: {package_dir}")
        return 0

    items = (json.load(open(args.fixture, encoding="utf-8"))
             if args.fixture else fetch_items())
    history = load_history(args.history)
    ranked = rank_items(items, limit=STORIES_PER_POST * 6,
                        exclude_links=history.get("used_links", []))
    stories = filter_unused(ranked, history)[:STORIES_PER_POST]
    if len(stories) < STORIES_PER_POST:
        print(f"WARNING: only {len(stories)} fresh, unused stories in the "
              f"last 72h; existing format needs {STORIES_PER_POST}. "
              "No package generated (failing closed, never padding).")
        return 0

    package_dir, manifest = generate_package(stories, out_root=args.out_root,
                                             date_str=date_str)
    record_used(history, stories, date_str, kind="carousel")
    save_history(history, args.history)
    print(f"Generated {package_dir}: {manifest['slide_count']} slides, "
          f"{len(stories)} stories, cover '{manifest['cover_title']}'")
    for story in stories:
        print(f" - {story.get('source')}: {story.get('title')}")
    output_path = os.getenv("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as fh:
            fh.write(f"package_dir={package_dir}\npackage_date={date_str}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
