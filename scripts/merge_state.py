#!/usr/bin/env python3
"""Union-merge state JSON files so concurrent workflow runs never conflict.

Usage: merge_state.py OURS THEIRS OUT
- history.json: used_links/used_titles (any list) = ordered union
- publish_state.json: published dict = union (THEIRS wins per key: newest record)
- audio_history/sources_dm: generic deep union (dicts merged, lists unioned)
Missing/invalid side treated as empty. Never raises on bad input.
"""
import json, sys

def load(p):
    try:
        with open(p) as f: return json.load(f)
    except Exception:
        return {}

def union(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for k, v in b.items():
            out[k] = union(out[k], v) if k in out else v
        return out
    if isinstance(a, list) and isinstance(b, list):
        out = list(a)
        for x in b:
            if x not in out: out.append(x)
        return out
    return b  # scalar: theirs (newest) wins

def main():
    ours, theirs, out = sys.argv[1], sys.argv[2], sys.argv[3]
    merged = union(load(ours), load(theirs))
    with open(out, "w") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)
        f.write("\n")

if __name__ == "__main__":
    main()
