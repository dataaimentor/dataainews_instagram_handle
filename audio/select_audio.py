"""Intelligent SFX selection + FFmpeg mixing for viral reels.

Scene emotion/intensity -> category, anti-repeat via history,
funny sounds never on serious/sensitive news, timed placement.
Freesound discovery via official API (CC0/CC-BY only); key from
FREESOUND_API_KEY env/secret, never logged, graceful when absent.
Mixkit / Meta Sound Collection are manual-curation only (SOURCES.md).
Optional audio: any failure returns the base track unchanged.
"""
import hashlib, json, os, subprocess, urllib.parse, urllib.request

try:
    from .validate_audio import licence_ok, load_manifest, validate_entry
except ImportError:  # direct script use
    from validate_audio import licence_ok, load_manifest, validate_entry

FUNNY = ("cat dog animal pet funny hilarious meme joke laugh cute baby "
         "dance singing talking translate").split()
CREEPY = ("creepy haunted ghost brain mind humanoid clone conscious "
          "mirror secret hidden mystery strange weird bizarre lip").split()
SERIOUS = ("death died killed attack war court lawsuit suicide lawsuit "
           "disaster crash victims injured arrest police tragedy "
           "explosion shooting").split()
TECH = ("ai model app software chip robot launch update windows chatgpt "
        "gemini phone device data cloud").split()
HYPE = ("breaking launches first fastest record million billion viral "
        "shocking finally").split()


def _hits(text, words):
    return sum(1 for w in words if w in text)


def analyse_scene(text):
    t = (text or "").lower()
    sensitive = _hits(t, SERIOUS) > 0
    if sensitive:
        emotion, cats = "serious", ["breaking-news", "dramatic-impacts"]
    elif _hits(t, FUNNY) > _hits(t, CREEPY):
        emotion, cats = "funny", ["funny-reactions", "transitions"]
    elif _hits(t, CREEPY):
        emotion, cats = "suspense", ["suspense", "dramatic-impacts"]
    elif _hits(t, TECH):
        emotion, cats = "technology", ["technology", "anime-hype"]
    else:
        emotion, cats = "breaking", ["breaking-news", "transitions"]
    intensity = min(5, 1 + _hits(t, HYPE) + (2 if sensitive else 0)
                    + (1 if "!" in (text or "") else 0))
    return {"emotion": emotion, "intensity": intensity,
            "categories": cats, "sensitive": sensitive}


def select_sfx(scenes, manifest=None, history=(), root=".",
               scene_seconds=6.0):
    """One SFX per scene (timed at scene start +0.15s), anti-repeat."""
    manifest = manifest or load_manifest()
    # Synth assets are generated on demand (not committed as binaries).
    if any(not os.path.exists(os.path.join(root, a["file"]))
           for a in manifest.get("assets", [])):
        try:
            from .generate_synth_assets import main as _gen
            _gen(root)
        except Exception:
            pass
    assets = [a for a in manifest.get("assets", [])
              if not validate_entry(a, root)]
    used, plan = set(history or ()), []
    for i, text in enumerate(scenes):
        info = analyse_scene(text)
        pool = [a for a in assets if a["category"] in info["categories"]]
        if info["sensitive"]:
            pool = [a for a in pool
                    if a["category"] != "funny-reactions"]
        if not pool:
            continue
        fresh = [a for a in pool if a["id"] not in used] or pool
        # deterministic pick, closest intensity, rotates by scene
        fresh.sort(key=lambda a: (info["categories"].index(a["category"]),
                                  abs(a["intensity"] - info["intensity"]),
                                  hashlib.sha256(
                                      (a["id"] + str(i)).encode()
                                  ).hexdigest()))
        pick = fresh[0]
        used.add(pick["id"])
        plan.append({"scene": i, "at_seconds": round(i * scene_seconds
                                                     + 0.15, 2),
                     "asset_id": pick["id"], "file": pick["file"],
                     "category": pick["category"],
                     "emotion": info["emotion"],
                     "intensity": info["intensity"],
                     "volume": round(0.10 + 0.03 * info["intensity"], 2),
                     "licence": pick["licence"],
                     "attribution_required":
                         pick["attribution_required"],
                     "creator": pick["creator"],
                     "source_url": pick["source_url"]})
    return plan


def attributions(plan):
    return [f"{p['creator']} ({p['licence']}) {p['source_url']}"
            for p in plan if p.get("attribution_required")]


def freesound_discover(query, api_key=None, limit=10, opener=None):
    """Official Freesound API search; CC0/CC-BY only. [] on any failure
    (no key, network, API down) — never raises, never logs the key."""
    key = api_key or os.environ.get("FREESOUND_API_KEY")
    if not key:
        return []
    params = urllib.parse.urlencode({
        "query": query, "page_size": limit,
        "fields": "id,name,username,license,url,tags,duration,previews",
        "filter": 'license:("Creative Commons 0" OR '
                  '"Attribution")'})
    req = urllib.request.Request(
        f"https://freesound.org/apiv2/search/text/?{params}",
        headers={"Authorization": f"Token {key}"})
    try:
        open_fn = opener or urllib.request.urlopen
        with open_fn(req, timeout=15) as resp:
            data = json.load(resp)
    except Exception:
        return []
    out = []
    for r in data.get("results", []):
        lic = (r.get("license") or "")
        norm = ("CC0" if any(x in lic.lower() for x in ("zero","cc0","commons 0"))
                else "CC-BY" if "attribution" in lic.lower()
                and "noncommercial" not in lic.lower() else lic)
        if not licence_ok(norm):
            continue
        out.append({"id": f"freesound-{r['id']}", "name": r.get("name"),
                    "creator": r.get("username"), "licence": norm,
                    "source": "Freesound", "source_url": r.get("url"),
                    "tags": r.get("tags", []),
                    "duration": r.get("duration"),
                    "commercial_use": True,
                    "attribution_required": norm != "CC0"})
    return out


def mix_sfx(base_path, plan, out_path, root=".", duration=None):
    """FFmpeg: base (narration+music) clear, SFX timed/controlled,
    fades, limiter anti-clipping. Returns base_path on any failure."""
    items = [(p, os.path.join(root, p["file"])) for p in plan
             if os.path.exists(os.path.join(root, p["file"]))]
    if not base_path or not os.path.exists(base_path) or not items:
        return base_path
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", base_path]
    for _, path in items:
        cmd += ["-i", path]
    filters, labels = ["[0:a]volume=1.0[base]"], ["[base]"]
    for idx, (p, _) in enumerate(items, 1):
        delay = int(p["at_seconds"] * 1000)
        filters.append(
            f"[{idx}:a]volume={p['volume']},"
            f"afade=t=in:d=0.03,afade=t=out:st=0.8:d=0.25,"
            f"adelay={delay}|{delay}[s{idx}]")
        labels.append(f"[s{idx}]")
    filters.append("".join(labels) +
                   f"amix=inputs={len(labels)}:duration=first:"
                   "dropout_transition=0,alimiter=limit=0.95[a]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "[a]",
            "-c:a", "pcm_s16le", out_path]
    try:
        subprocess.run(cmd, check=True, timeout=120)
        return out_path if os.path.exists(out_path) else base_path
    except Exception:
        return base_path
