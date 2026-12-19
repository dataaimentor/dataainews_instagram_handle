"""SOURCES comment-to-DM poller (every 15 min via workflow).

Secrets (names only): IG_USER_ID, IG_ACCESS_TOKEN; token needs
instagram_manage_comments + instagram_manage_messages beyond
publishing scopes. State: state/sources_dm_state.json.
"""
import argparse, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.sources_dm import (STATE_PATH, SourcesDMClient, load_dm_state,
                            load_registry, poll_once, save_dm_state)

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", default=STATE_PATH)
    p.add_argument("--packages-root", default="published-reels")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args(argv)
    registry = load_registry(packages_root=args.packages_root)
    state = load_dm_state(args.state)
    print(f"registry packages: {sorted(registry)}; "
          f"state entries: {len(state['entries'])}")
    if args.dry_run:
        return 0
    ig, token = os.getenv("IG_USER_ID", ""), os.getenv("IG_ACCESS_TOKEN", "")
    if not ig or not token:
        print("Missing IG_USER_ID / IG_ACCESS_TOKEN; nothing polled.")
        return 0
    try:
        summary = poll_once(SourcesDMClient(ig, token), state, registry)
    except Exception as exc:
        print(f"poller failed: {exc}")
        print("Check scopes: instagram_manage_comments + "
              "instagram_manage_messages required.")
        save_dm_state(state, args.state)
        return 1
    save_dm_state(state, args.state)
    print(json.dumps(summary, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
