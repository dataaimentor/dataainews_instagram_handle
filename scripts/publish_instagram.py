"""Publish a Data AI News carousel/reel via Meta Graph API (gated).

Carousel packages use the existing-post layout: published/YYYY-MM-DD/
with 01-cover.jpg .. 10-cta.jpg, caption.txt, metadata.json.
Default dry-run; real publishing needs AUTO_PUBLISH=true AND
--no-dry-run plus IG_USER_ID / IG_ACCESS_TOKEN secrets.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.carousel_pipeline import ist_today
from src.instagram_publisher import carousel_media_urls, publish


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=["carousel", "reel"], default="carousel")
    parser.add_argument("--date", default=None)
    parser.add_argument("--video-url", default=None)
    parser.add_argument("--cover-url", default=None)
    parser.add_argument("--caption-file", default=None)
    parser.add_argument("--no-dry-run", action="store_true")
    parser.add_argument("--slot", default=None,
                        help="viral-13 / viral-21 slot guard + package")
    args = parser.parse_args(argv)

    date_str = args.date or ist_today()
    image_urls = None
    if args.kind == "carousel":
        package_dir = Path("published") / date_str
        if not (package_dir / "metadata.json").exists():
            print(f"No carousel package for {date_str} at {package_dir}; nothing to publish.")
            return 0
        slides = sorted(p.name for p in package_dir.glob("*.jpg"))
        if len(slides) != 10:
            print(f"Expected 10 slides in {package_dir}, found {len(slides)}; refusing.")
            return 1
        image_urls = carousel_media_urls(date_str, slides)
        caption_file = args.caption_file or str(package_dir / "caption.txt")
    else:
        # Auto-discover committed evening-reel package; explicit
        # --video-url/--cover-url/--caption-file still win.
        package_dir = (Path("published-viral") / f"{date_str}-{args.slot}"
                       if args.slot else Path("published-reels") / date_str)
        if args.video_url is None and (package_dir / "reel.mp4").exists():
            if args.slot:
                from src.viral_reel import viral_media_urls
                args.video_url, auto_cover = viral_media_urls(
                    date_str, args.slot)
            else:
                from src.evening_reel import reel_media_urls
                args.video_url, auto_cover = reel_media_urls(date_str)
            if args.cover_url is None and (package_dir / "cover.jpg").exists():
                args.cover_url = auto_cover
        caption_file = args.caption_file or (
            str(package_dir / "caption.txt")
            if (package_dir / "caption.txt").exists() else None)
        if not args.video_url:
            print(f"No reel package for {date_str} at {package_dir} and "
                  "no --video-url; nothing to publish.")
            return 0
    caption = ""
    if caption_file and os.path.exists(caption_file):
        caption = open(caption_file, encoding="utf-8").read().strip()
    result = publish(kind=args.kind, date_str=date_str, caption=caption,
                     image_urls=image_urls, video_url=args.video_url,
                     cover_url=args.cover_url, dry_run=not args.no_dry_run,
                     slot=args.slot)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] in ("published", "dry_run", "already_published") else 1


if __name__ == "__main__":
    raise SystemExit(main())
