"""Generate today's @dataainews carousel package (IST date).

Existing-post format: 10 slides (cover + 8 stories + CTA), 2160x2700,
hand-drawn Caveat+Kalam. EVERY trigger (manual or scheduled) fetches
fresh stories and regenerates the package, even if today's folder
already exists: dedupe vs state/history.json + all existing packages
(incl. earlier same-day runs), so re-triggers never repeat stories.
If the fresh 72h pool is short, the window expands before any reuse.
Publish duplicate guard per date is separate and unchanged.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.carousel_pipeline import (HISTORY_PATH, STORIES_PER_POST,
                                   generate_package, ist_today, load_history,
                                   package_story_links, record_used,
                                   save_history, select_fresh_stories)
from src.news_fetcher import fetch_items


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
    # No skip-if-exists: every pull/trigger gets fresh news and a fresh
    # package for the date (--force kept for CLI compatibility).
    items = (json.load(open(args.fixture, encoding="utf-8"))
             if args.fixture else fetch_items(limit=60))
    history = load_history(args.history)
    pkg_links, pkg_titles = package_story_links(args.out_root)
    stories, info = select_fresh_stories(
        items, history, extra_links=pkg_links, extra_titles=pkg_titles)
    print(f"fresh selection: {info['fresh']} new, "
          f"{len(info['reused'])} reused (last resort), "
          f"window {info['window_hours']:.0f}h")
    if len(stories) < STORIES_PER_POST:
        print(f"WARNING: only {len(stories)} stories available even after "
              "expanding the window; existing format needs "
              f"{STORIES_PER_POST}. No package generated.")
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
