"""Source-grounded narration generation with ordered local open-weight fallbacks."""
import os, requests

def generate_script(story):
    title=story["title"]
    summary=" ".join(story.get("summary","").split())
    base=os.getenv("LLM_BASE_URL","").rstrip("/")
    key=os.getenv("LLM_API_KEY","")
    # Free-only policy: local model endpoints only, never a paid API.
    if base and not base.startswith(("http://127.0.0.1", "http://localhost")):
        base = ""
    models=[m.strip() for m in os.getenv("LLM_MODELS",os.getenv("LLM_MODEL","qwen2.5vl:3b")).split(",") if m.strip() and m.strip().lower().startswith(("qwen2.5", "qwen3"))]
    prompt=f"""Create a 35-second Instagram tech-news explainer. Use only supplied source details; do not invent facts. Output plain narration, 75-95 words, with hook, what happened, why it matters, cautious takeaway and CTA. Title: {title}. Source summary: {summary}. Source URL: {story['link']}"""
    if base and key:
        failures=[]
        for model in models:
            try:
                response=requests.post(base+"/chat/completions",
                    headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},
                    json={"model":model,"messages":[{"role":"user","content":prompt}],"temperature":0.4},
                    timeout=90)
                response.raise_for_status()
                text=response.json()["choices"][0]["message"]["content"].strip()
                if len(text.split()) < 55:
                    raise ValueError("Model returned fewer than 55 narration words")
                print(f"Script generated with model: {model}")
                return text
            except Exception as exc:
                failures.append(f"{model}: {type(exc).__name__}: {exc}")
                print("Script model failed; trying next fallback:", failures[-1])
        raise RuntimeError("All configured narration models failed: "+" | ".join(failures))
    return f"Here is a development worth watching. {title}. {summary[:450]} Read the original report before drawing conclusions. This could matter to people building with data, AI and cloud technology. Follow Data AI News for clear, source-linked updates."
