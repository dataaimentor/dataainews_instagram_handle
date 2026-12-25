"""Evening music carousel: fresh package + video slides + IG publish.

Separate from morning flow: published-music/<date>/, guard
<date>:carousel-music, IG only (no crosspost). Scheduled 16:00 IST
by .github/workflows/evening-music-carousel.yml; manual dispatch
publishes only with --publish. Dry-run is the default.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.carousel_music import (OUT_ROOT, music_media_urls,
                                publish_music_carousel,
                                render_video_slides)
from src.carousel_pipeline import (HISTORY_PATH, STORIES_PER_POST,
                                   generate_package, ist_today,
                                   load_history, package_story_links,
                                   record_used, save_history,
                                   select_fresh_stories)
from src.instagram_publisher import STATE_PATH, load_publish_state
from src.news_fetcher import fetch_items


def generate_evening_package(date_str, fixture=None):
    items = (json.load(open(fixture, encoding="utf-8")) if fixture
             else fetch_items(limit=60))
    history = load_history(HISTORY_PATH)
    links, titles = [], []
    for root in ("published", OUT_ROOT):
        pkg_links, pkg_titles = package_story_links(root)
        links += pkg_links
        titles += pkg_titles
    stories, info = select_fresh_stories(
        items, history, extra_links=links, extra_titles=titles)
    print(f"evening fresh selection: {info['fresh']} new, "
          f"{len(info['reused'])} reused (last resort), "
          f"window {info['window_hours']:.0f}h")
    if len(stories) < STORIES_PER_POST:
        print("WARNING: <8 stories even after widening; no package.")
        return None
    package_dir, manifest = generate_package(
        stories, out_root=OUT_ROOT, date_str=date_str)
    record_used(history, stories, date_str, kind="carousel-music")
    save_history(history, HISTORY_PATH)
    print(f"Generated {package_dir}: cover '{manifest['cover_title']}'")
    return package_dir


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default=None)
    parser.add_argument("--fixture", default=None)
    parser.add_argument("--generate-only", action="store_true")
    parser.add_argument("--publish-only", action="store_true")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    date_str = args.date or ist_today()
    package_dir = Path(OUT_ROOT) / date_str
    guard = load_publish_state(STATE_PATH).get("published", {}).get(
        f"{date_str}:carousel-music")
    if guard and not args.force:
        print(f"already_published {date_str}:carousel-music "
              f"{guard.get('permalink', '')}")
        return 0
    if not args.publish_only:
        if generate_evening_package(date_str, args.fixture) is None:
            return 0
        mp4s = render_video_slides(str(package_dir), date_str)
        print(f"Rendered {len(mp4s)} video slides with synth music")
    if args.generate_only:
        return 0
    mp4s = sorted(p.name for p in package_dir.glob("*.mp4"))
    if len(mp4s) != 10:
        print(f"Expected 10 MP4s in {package_dir}, found {len(mp4s)}")
        return 1
    caption = (package_dir / "caption.txt").read_text(
        encoding="utf-8").strip()
    result = publish_music_carousel(
        date_str, caption, music_media_urls(date_str, mp4s),
        dry_run=not args.publish)
    print(json.dumps(result, ensure_ascii=False)[:2000])
    return 0 if result["status"] in (
        "published", "already_published", "dry_run") else 1


if __name__ == "__main__":
    raise SystemExit(main())
