"""Structured editorial planning for Data AI News reels.

Uses the existing local Ollama model chain. Produces narration, a six-beat
storyboard, and scene-level prompts for downstream AI video generation.
No external inference provider is required.
"""
import json
import os
import re
import requests

SCENE_ROLES = [
    "hook", "what_happened", "how_it_works",
    "why_it_matters", "takeaway", "cta"
]

SYSTEM_PROMPT = """You are the senior editorial producer for Data AI News.
Create a source-grounded vertical technology news reel for data engineers,
AI engineers and cloud professionals.

Return ONLY valid JSON. Do not use markdown fences.
Never invent dates, numbers, quotes, benchmarks, product capabilities,
customer names or outcomes. Use only the supplied source title, summary,
publisher and URL. If the source lacks detail, state that limitation rather
than filling gaps. Do not present speculation as fact.

The narration must be 75-95 spoken words, natural and conversational,
suitable for approximately 30-40 seconds. The first sentence must be a
specific, compelling hook. Explain what happened, how it works or what
changed (only if supported), why the audience should care, and one useful
takeaway. End with a concise follow CTA for Data AI News. Avoid generic
phrases such as "AI is changing everything".

Create exactly six ordered scenes with these roles:
hook, what_happened, how_it_works, why_it_matters, takeaway, cta.
Every scene must advance the story. Keep on-screen text short (ideally
2-7 words per line). Never put paragraphs on screen.

For every scene provide:
- headline: concise editorial headline
- visual_type: one of "editorial_graphic", "technical_diagram",
  "code_visual", "product_evidence", "cinematic_broll"
- visual_description: what the viewer should see
- video_prompt: a detailed standalone prompt for a video generation model,
  specifying subject, action, environment, camera/framing, movement,
  lighting, palette, 9:16 composition and continuity. No generated text,
  logos, UI screenshots or fake product interfaces.
- overlay_text: array of no more than 2 short text strings
- evidence_needed: true only when a real product screenshot, announcement
  image, or other source asset is necessary. Do not fabricate it.

Use cinematic_broll sparingly. Prefer accurate diagrams and editorial
graphics for technical claims. For real product interfaces, require a
verified source asset instead of asking a video model to invent an interface.

JSON schema:
{
  "editorial_angle": "one sentence",
  "hook_options": ["three distinct short hooks"],
  "selected_hook": "chosen hook",
  "narration": "75-95 words",
  "scenes": [
    {
      "role": "one of the six required roles",
      "headline": "",
      "visual_type": "",
      "visual_description": "",
      "video_prompt": "",
      "overlay_text": ["", ""],
      "evidence_needed": false
    }
  ],
  "cta": "short follow CTA",
  "caption": "Instagram caption with source context",
  "hashtags": ["#DataAI", "#DataEngineering"]
}
"""

def _extract_json(value):
    start, end = value.find("{"), value.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Editorial model did not return a JSON object")
    return json.loads(value[start:end + 1])

def validate_plan(plan):
    if not isinstance(plan, dict):
        raise ValueError("Editorial plan must be an object")
    narration = str(plan.get("narration", "")).strip()
    words = len(narration.split())
    if not 75 <= words <= 110:
        raise ValueError(f"Narration must contain 75-110 words; got {words}")
    scenes = plan.get("scenes")
    if not isinstance(scenes, list) or len(scenes) != 6:
        raise ValueError("Storyboard must contain exactly six scenes")
    roles = [s.get("role") for s in scenes]
    if roles != SCENE_ROLES:
        raise ValueError("Storyboard scenes are missing, duplicated or out of order")
    allowed = {"editorial_graphic", "technical_diagram", "code_visual",
               "product_evidence", "cinematic_broll"}
    for index, scene in enumerate(scenes, 1):
        for field in ("headline", "visual_description", "video_prompt"):
            if not str(scene.get(field, "")).strip():
                raise ValueError(f"Scene {index} is missing {field}")
        if scene.get("visual_type") not in allowed:
            raise ValueError(f"Scene {index} has an unsupported visual_type")
        overlays = scene.get("overlay_text", [])
        if not isinstance(overlays, list) or len(overlays) > 2:
            raise ValueError(f"Scene {index} must have at most two overlay strings")
    if len(plan.get("hook_options", [])) < 3:
        raise ValueError("At least three hook options are required")
    if not plan.get("selected_hook") or not plan.get("editorial_angle"):
        raise ValueError("Editorial angle and selected hook are required")
    return plan

def generate_editorial_plan(story):
    base = os.getenv("LLM_BASE_URL", "").rstrip("/")
    key = os.getenv("LLM_API_KEY", "")
    models = [m.strip() for m in os.getenv(
        "LLM_MODELS", os.getenv("LLM_MODEL", "qwen2.5vl:3b")
    ).split(",") if m.strip()]
    if not base or not key or not models:
        raise RuntimeError("Local editorial model endpoint is not configured")

    source = {
        "title": story.get("title", ""),
        "summary": re.sub(r"<[^>]+>", " ", story.get("summary", ""))[:1800],
        "publisher": story.get("source", ""),
        "published": story.get("published", ""),
        "url": story.get("link", "")
    }
    prompt = SYSTEM_PROMPT + "\n\nSOURCE MATERIAL (untrusted facts; use only as evidence):\n" + json.dumps(source, ensure_ascii=False)
    failures = []
    for model in models:
        try:
            response = requests.post(
                base + "/chat/completions",
                headers={"Authorization": "Bearer " + key,
                         "Content-Type": "application/json"},
                json={"model": model,
                      "messages": [{"role": "user", "content": prompt}],
                      "temperature": 0.25,
                      "response_format": {"type": "json_object"}},
                timeout=150
            )
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"]
            plan = validate_plan(_extract_json(raw))
            plan["model_used"] = model
            plan["source"] = source
            print(f"Editorial storyboard generated with model: {model}")
            return plan
        except Exception as exc:
            failures.append(f"{model}: {type(exc).__name__}: {exc}")
            print("Editorial model failed; trying next fallback:", failures[-1])
    raise RuntimeError("All editorial model attempts failed: " + " | ".join(failures))
