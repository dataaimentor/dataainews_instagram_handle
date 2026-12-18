"""Publish a Data AI News carousel/reel via Meta Graph API (gated).

Default is dry-run. Real publishing requires BOTH:
  AUTO_PUBLISH=true (repo variable) AND --no-dry-run
plus secrets IG_USER_ID / IG_ACCESS_TOKEN in the environment.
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
    parser.add_argument("--date", default=None, help="YYYY-MM-DD (IST)")
    parser.add_argument("--video-url", default=None,
                        help="public HTTPS URL of the reel MP4 (reel kind)")
    parser.add_argument("--cover-url", default=None)
    parser.add_argument("--caption-file", default=None)
    parser.add_argument("--no-dry-run", action="store_true",
                        help="actually publish (still needs AUTO_PUBLISH=true)")
    args = parser.parse_args(argv)

    date_str = args.date or ist_today()
    image_urls = None
    if args.kind == "carousel":
        package_dir = Path("published") / date_str
        manifest_path = package_dir / "manifest.json"
        if not manifest_path.exists():
            print(f"No carousel package for {date_str} at {package_dir}; "
                  "nothing to publish.")
            return 0
        manifest = json.load(open(manifest_path, encoding="utf-8"))
        image_urls = carousel_media_urls(date_str, manifest["slides"])
        caption_file = args.caption_file or str(package_dir / "caption.md")
    else:
        caption_file = args.caption_file
    caption = ""
    if caption_file and os.path.exists(caption_file):
        caption = open(caption_file, encoding="utf-8").read().strip()

    result = publish(
        kind=args.kind, date_str=date_str, caption=caption,
        image_urls=image_urls, video_url=args.video_url,
        cover_url=args.cover_url, dry_run=not args.no_dry_run,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] in (
        "published", "dry_run", "already_published") else 1


if __name__ == "__main__":
    raise SystemExit(main())
