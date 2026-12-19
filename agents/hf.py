"""Hugging Face open-source model registry + router.

Token: HF_TOKEN env / GitHub secret only. Never logged, never returned.
Every model is licence-checked against an allowlist before use; unknown
or non-commercial licences are rejected. Any HF failure (no token, API
down, licence reject) gracefully falls back to the current local/Qwen
path — pipelines never fail because HF is unavailable.
"""
import hashlib, json, os, time

ALLOWED_LICENCES = {"apache-2.0", "mit", "bsd-3-clause", "cc0-1.0", "cc-by-4.0"}
REGISTRY = {
    "text_polish": {"model": "Qwen/Qwen2.5-7B-Instruct", "licence": "apache-2.0",
                    "fallback": "local-qwen"},
    "embeddings":  {"model": "sentence-transformers/all-MiniLM-L6-v2",
                    "licence": "apache-2.0", "fallback": "keyword-ranking"},
    "ranking":     {"model": "sentence-transformers/all-MiniLM-L6-v2",
                    "licence": "apache-2.0", "fallback": "keyword-ranking"},
    "tts":         {"model": "hexgrad/Kokoro-82M", "licence": "apache-2.0",
                    "fallback": "kokoro-onnx-local"},
    "asr":         {"model": "openai/whisper-large-v3-turbo", "licence": "mit",
                    "fallback": "none-optional"},
    "image":       {"model": "black-forest-labs/FLUX.1-schnell",
                    "licence": "apache-2.0", "fallback": "css-visuals"},
}
CACHE_DIR = os.getenv("HF_CACHE_DIR", ".cache/hf-router")
_cache = {}

def licence_ok(entry):
    return str(entry.get("licence", "")).lower() in ALLOWED_LICENCES

def registry():
    return {k: {**v, "licence_ok": licence_ok(v),
                "token_configured": bool(os.getenv("HF_TOKEN"))}
            for k, v in REGISTRY.items()}

def _cache_get(key):
    if key in _cache: return _cache[key]
    try:
        with open(os.path.join(CACHE_DIR, key + ".json")) as f:
            data = json.load(f)
        if time.time() - data["ts"] < 86400:
            _cache[key] = data["value"]; return data["value"]
    except (OSError, ValueError, KeyError):
        pass
    return None

def _cache_put(key, value):
    _cache[key] = value
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(os.path.join(CACHE_DIR, key + ".json"), "w") as f:
            json.dump({"ts": time.time(), "value": value}, f)
    except OSError:
        pass

def hf_infer(task, inputs, opener=None, timeout=30):
    """Route a task to its HF model; return dict, never raise, never log token.

    Result: {ok, source: 'huggingface'|'fallback', model/fallback, output?}
    """
    entry = REGISTRY.get(task)
    if entry is None:
        return {"ok": False, "source": "fallback", "error": f"unknown task {task}"}
    if not licence_ok(entry):
        return {"ok": False, "source": "fallback", "fallback": entry["fallback"],
                "error": f"licence {entry['licence']} not allowlisted"}
    token = os.getenv("HF_TOKEN", "")
    if not token:
        return {"ok": False, "source": "fallback", "fallback": entry["fallback"],
                "error": "HF_TOKEN not set"}
    key = hashlib.sha256(f"{task}:{json.dumps(inputs, sort_keys=True, default=str)}"
                         .encode()).hexdigest()[:24]
    cached = _cache_get(key)
    if cached is not None:
        return {"ok": True, "source": "huggingface-cache",
                "model": entry["model"], "output": cached}
    try:
        if opener is None:
            import requests
            opener = lambda url, **kw: requests.post(url, timeout=timeout, **kw)
        resp = opener(
            f"https://api-inference.huggingface.co/models/{entry['model']}",
            headers={"Authorization": f"Bearer {token}"},  # header only, never logged
            json={"inputs": inputs})
        if getattr(resp, "status_code", 200) != 200:
            raise RuntimeError(f"HF HTTP {resp.status_code}")
        output = resp.json()
        _cache_put(key, output)
        return {"ok": True, "source": "huggingface",
                "model": entry["model"], "output": output}
    except Exception as e:
        return {"ok": False, "source": "fallback", "fallback": entry["fallback"],
                "error": str(e)[:200].replace(token, "***") if token else str(e)[:200]}
