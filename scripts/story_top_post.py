"""CLI: top-post Story, 3 slots/day IST 12:30/17:30/20:30.

Workflow runs --generate-only, commits published-stories/ (so the raw
GitHub image_url exists), then --publish-only. Manual local run without
--publish is generate-only (dry). Secrets: IG_USER_ID / IG_ACCESS_TOKEN.
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.story_top_post import SLOTS, generate, publish_generated


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--slot", required=True, choices=sorted(SLOTS))
    parser.add_argument("--date", default=datetime.now(
        ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d"))
    parser.add_argument("--generate-only", action="store_true")
    parser.add_argument("--publish-only", action="store_true")
    parser.add_argument("--publish", action="store_true",
                        help="generate then publish (image must be committed "
                             "first for raw URL; workflow splits the steps)")
    args = parser.parse_args()

    ig_user_id = os.environ.get("IG_USER_ID", "")
    token = os.environ.get("IG_ACCESS_TOKEN", "")
    if not ig_user_id or not token:
        print("IG_USER_ID / IG_ACCESS_TOKEN secrets missing", file=sys.stderr)
        return 2

    if args.publish_only:
        result = publish_generated(args.date, args.slot, ig_user_id, token)
    else:
        result = generate(args.date, args.slot, ig_user_id, token)
        print(json.dumps(result, ensure_ascii=False))
        if args.publish and result.get("status") == "generated":
            result = publish_generated(args.date, args.slot,
                                       ig_user_id, token)
        else:
            return 0
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
