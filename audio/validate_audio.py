"""Licence/quality validation for the viral audio library.

Only CC0, CC-BY and our own original synth assets are accepted.
CC-BY-NC/ND/SA, unclear or missing licences are rejected. Every asset
needs source URL, creator, exact licence, commercial eligibility,
attribution requirement and download/creation date.
"""
import json, os, wave

ALLOWED = {"CC0", "CC-BY", "CC-BY-4.0", "CC0-1.0", "ORIGINAL-SYNTH"}
CATEGORIES = ("funny-reactions", "dramatic-impacts", "suspense",
              "breaking-news", "transitions", "anime-hype", "technology")
REQUIRED = ("id", "file", "category", "source", "source_url", "creator",
            "licence", "commercial_use", "attribution_required",
            "download_date", "tags", "emotion", "intensity")


def licence_ok(licence):
    lic = (licence or "").strip().upper()
    if any(x in lic for x in ("NC", "ND", "SA")):
        return False
    return lic in ALLOWED or lic.startswith("CC-BY-4") or lic == "CC0"


def validate_entry(entry, root="."):
    errors = []
    for field in REQUIRED:
        if entry.get(field) in (None, "", []):
            errors.append(f"{entry.get('id','?')}: missing {field}")
    if not licence_ok(entry.get("licence")):
        errors.append(f"{entry.get('id','?')}: licence rejected "
                      f"{entry.get('licence')!r}")
    if entry.get("commercial_use") is not True:
        errors.append(f"{entry.get('id','?')}: not commercial-use eligible")
    if entry.get("category") not in CATEGORIES:
        errors.append(f"{entry.get('id','?')}: bad category")
    path = os.path.join(root, entry.get("file", ""))
    if entry.get("file") and not os.path.exists(path):
        errors.append(f"{entry.get('id','?')}: file missing {path}")
    elif path.endswith(".wav") and os.path.exists(path):
        try:
            with wave.open(path) as wf:
                if wf.getnframes() == 0:
                    errors.append(f"{entry.get('id','?')}: empty wav")
        except Exception as exc:
            errors.append(f"{entry.get('id','?')}: unreadable wav {exc}")
    return errors


def load_manifest(path=None):
    path = path or os.path.join(os.path.dirname(__file__),
                                "audio_manifest.json")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def validate_manifest(manifest=None, root="."):
    manifest = manifest or load_manifest()
    errors, seen = [], set()
    for entry in manifest.get("assets", []):
        if entry.get("id") in seen:
            errors.append(f"duplicate id {entry.get('id')}")
        seen.add(entry.get("id"))
        errors += validate_entry(entry, root)
    return errors


if __name__ == "__main__":
    import sys
    errs = validate_manifest(root=sys.argv[1] if len(sys.argv) > 1 else ".")
    print("\n".join(errs) if errs else
          f"OK: {len(load_manifest()['assets'])} assets valid")
    raise SystemExit(1 if errs else 0)
