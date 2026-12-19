"""Hugging Face open-source model registry — FREE / LOCAL ONLY.

Policy (user, 2026-12-19): only entirely free models. The Hugging Face
Inference API / Inference Providers are NEVER called: they consume
credits and can require payment. Hugging Face is used only as a free
source for downloading open-weight model files to run locally
(e.g. Kokoro/Piper voice weights, Ollama Qwen weights). No HF_TOKEN
is required for any pipeline; if one is present it is ignored here.

`hf_infer` is kept for MCP/API compatibility but performs no network
inference: it always routes to the local fallback for the task, so
callers degrade gracefully to the local open model already in use.
"""

ALLOWED_LICENCES = {"apache-2.0", "mit", "bsd-3-clause", "cc0-1.0", "cc-by-4.0"}
# Primary = local open model actually used. `model` records the upstream
# open-weight source for optional free local download only.
REGISTRY = {
    "text_polish": {"model": "Qwen/Qwen2.5-7B-Instruct", "licence": "apache-2.0",
                    "fallback": "local-qwen", "mode": "local-only"},
    "embeddings":  {"model": "sentence-transformers/all-MiniLM-L6-v2",
                    "licence": "apache-2.0", "fallback": "keyword-ranking",
                    "mode": "local-only"},
    "ranking":     {"model": "sentence-transformers/all-MiniLM-L6-v2",
                    "licence": "apache-2.0", "fallback": "keyword-ranking",
                    "mode": "local-only"},
    "tts":         {"model": "hexgrad/Kokoro-82M", "licence": "apache-2.0",
                    "fallback": "kokoro-onnx-local", "mode": "local-only"},
    "asr":         {"model": "openai/whisper-large-v3-turbo", "licence": "mit",
                    "fallback": "none-optional", "mode": "local-only"},
    "image":       {"model": "black-forest-labs/FLUX.1-schnell",
                    "licence": "apache-2.0", "fallback": "css-visuals",
                    "mode": "local-only"},
}

def licence_ok(entry):
    return str(entry.get("licence", "")).lower() in ALLOWED_LICENCES

def registry():
    return {k: {**v, "licence_ok": licence_ok(v),
                "inference_api": "disabled-free-only",
                "token_required": False}
            for k, v in REGISTRY.items()}

def hf_infer(task, inputs, opener=None, timeout=30):
    """Route a task to its LOCAL free fallback; never call HF inference.

    `opener`/`timeout` are accepted for compatibility and never used —
    no network request is made and no credits can be consumed.
    Result: {ok, source: 'fallback', fallback, model, error}
    """
    entry = REGISTRY.get(task)
    if entry is None:
        return {"ok": False, "source": "fallback", "error": f"unknown task {task}"}
    if not licence_ok(entry):
        return {"ok": False, "source": "fallback", "fallback": entry["fallback"],
                "error": f"licence {entry['licence']} not allowlisted"}
    return {"ok": False, "source": "fallback", "fallback": entry["fallback"],
            "model": entry["model"],
            "error": "free-only policy: HF inference API disabled, use local model"}
