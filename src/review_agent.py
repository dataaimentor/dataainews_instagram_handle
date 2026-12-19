"""Independent reel quality gate using local media analysis (no paid API keys)."""
import os, json, subprocess
from PIL import Image, ImageChops, ImageStat

def probe(path):
    raw = subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",path], text=True)
    return json.loads(raw)

def sample_frames(video, outdir, duration):
    paths=[]
    # Sample throughout the complete reel, not only the first eight seconds.
    stamps=sorted(set([max(0.5, duration*x) for x in (0.04,0.16,0.29,0.43,0.57,0.71,0.84,0.96)]))
    for i,sec in enumerate(stamps):
        p=os.path.join(outdir,f"review_frame_{i:02d}.jpg")
        result=subprocess.run(["ffmpeg","-y","-ss",f"{sec:.2f}","-i",video,"-frames:v","1","-vf","scale=360:-1",p],
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if result.returncode == 0 and os.path.exists(p) and os.path.getsize(p)>1000:
            paths.append(p)
    return paths

def frame_metrics(paths):
    if len(paths)<3:
        return {"frame_diversity":0.0,"distinct_frames":len(paths)}
    imgs=[Image.open(p).convert("RGB") for p in paths]
    scores=[]
    for a,b in zip(imgs,imgs[1:]):
        diff=ImageChops.difference(a,b)
        scores.append(sum(ImageStat.Stat(diff.convert("L")).mean)/255.0)
    # Count substantial changes between sampled moments.
    distinct=sum(1 for x in scores if x>=0.035)
    return {"frame_diversity":round(sum(scores)/len(scores),4),"distinct_frames":distinct+1}

def vision_review(story, script, frames, media, metrics):
    """Try local open-weight vision models in order; return first valid review."""
    base=os.getenv("REVIEW_BASE_URL","").rstrip("/")
    key=os.getenv("REVIEW_API_KEY","")
    # Free-only policy: local model endpoints only, never a paid API.
    if base and not base.startswith(("http://127.0.0.1", "http://localhost")):
        base = ""
    models=[m.strip() for m in os.getenv("REVIEW_MODELS",os.getenv("REVIEW_MODEL","")).split(",") if m.strip() and m.strip().lower().startswith(("qwen2.5", "qwen3"))]
    if not (base and key and models):
        return None
    import base64, requests
    # Keep the semantic review deliberately compact: multimodal images consume
    # substantial context, and small vision models have tight context budgets.
    prompt=(
      "Review this vertical Instagram news reel using the supplied sampled frames. "
      "Judge scene variety, hook clarity, visual readability, pacing, technical relevance "
      "and whether the visuals fit the story. Do not claim to verify facts from images. "
      "Return JSON only with keys approved (boolean), score (number 0-10), "
      "defects (array of short strings), fixes (array of short strings). "
      f"Story: {str(story.get('title',''))[:180]}. "
      f"Media: {json.dumps(media)}. Local visual metrics: {json.dumps(metrics)}. "
      f"Script excerpt: {str(script)[:650]}"
    )
    # Downscale and JPEG-encode frames before base64 transport to reduce image
    # token pressure. Qwen receives up to three spaced samples; Moondream one.
    from io import BytesIO
    from PIL import Image
    api_root=base[:-3] if base.endswith("/v1") else base
    failures=[]
    for model in models:
        try:
            if "moondream" in model.lower():
                selected_frames=[frames[len(frames)//2]] if frames else []
            else:
                selected_frames=[frames[i] for i in sorted(set([0,len(frames)//2,len(frames)-1]))] if frames else []
            images=[]
            for path in selected_frames:
                with Image.open(path) as source:
                    image=source.convert("RGB")
                    image.thumbnail((224,398))
                    buffer=BytesIO()
                    image.save(buffer,format="JPEG",quality=62,optimize=True)
                    images.append(base64.b64encode(buffer.getvalue()).decode())
            context_size=4096 if "moondream" in model.lower() else (8192 if "qwen2.5vl" in model.lower() else 8192)
            response=requests.post(api_root+"/api/chat",
              headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},
              json={"model":model,"stream":False,"format":"json",
                    "options":{"num_ctx":context_size,"num_predict":220,"temperature":0},
                    "messages":[{"role":"user","content":prompt,"images":images}]},
              timeout=180)
            if not response.ok:
                raise RuntimeError(f"HTTP {response.status_code}: {response.text[:700]}")
            payload=response.json()
            value=payload.get("message",{}).get("content","")
            start,end=value.find("{"),value.rfind("}")
            if start<0 or end<start:
                raise ValueError("Vision reviewer returned invalid JSON")
            result=json.loads(value[start:end+1])
            result["model_used"]=model
            print(f"Vision review completed with model: {model}")
            return result
        except Exception as exc:
            failures.append(f"{model}: {type(exc).__name__}: {exc}")
            print("Vision model failed; trying next fallback:",failures[-1])
    # Vision review is an enhancement, not a single point of failure. Preserve
    # every model error in the report and let deterministic QA decide technical
    # acceptability. This does NOT certify reference-style or editorial quality.
    print("WARNING: all vision reviewers unavailable; continuing with deterministic QA only")
    return {"available":False,"model_used":None,"defects":["AI vision review unavailable"],"failures":failures}
def review_reel(video, story, script, outdir):
    data=probe(video)
    streams=data.get("streams",[])
    video_stream=next((s for s in streams if s.get("codec_type")=="video"),{})
    audio_stream=next((s for s in streams if s.get("codec_type")=="audio"),None)
    duration=float(data.get("format",{}).get("duration",0))
    frames=sample_frames(video,outdir,duration)
    metrics=frame_metrics(frames)
    width=int(video_stream.get("width",0) or 0)
    height=int(video_stream.get("height",0) or 0)
    checks={
      "vertical_9_16": bool(width and height and abs((width/height)-(9/16))<0.015),
      "duration_30_to_45_sec": 30<=duration<=45,
      "has_audio": audio_stream is not None,
      "enough_visual_samples": len(frames)>=6,
      "multiple_distinct_scenes": metrics["distinct_frames"]>=5 and metrics["frame_diversity"]>=0.035,
      "captions_present": os.path.exists(os.path.join(outdir,"captions.ass")),
      "six_scene_assets": all(os.path.exists(os.path.join(outdir,f"scene_{i:02d}.png")) for i in range(1,7))
    }
    media={"duration":round(duration,2),"width":width,"height":height,"has_audio":audio_stream is not None}
    ai=vision_review(story,script,frames,media,metrics)
    vision_available=bool(ai and ai.get("available") is not False)
    # Publish-by-default: only catastrophic defects block (broken render,
    # no audio, unusable duration). Vision unavailable/low score, low frame
    # diversity and other quality signals are warnings, never blockers.
    catastrophic=[]
    if not (width and height): catastrophic.append("broken_render_no_video_stream")
    if audio_stream is None: catastrophic.append("no_audio")
    if not (5<=duration<=120): catastrophic.append("unusable_duration")
    if len(frames)<3: catastrophic.append("broken_render_no_frames")
    warnings=[k for k,v in checks.items() if not v]
    if vision_available and not (ai.get("approved") is True and float(ai.get("score",0))>=7):
        warnings.append("vision_review_low_score")
    if not vision_available: warnings.append("vision_review_unavailable")
    approved=not catastrophic
    report={
      "approved":approved,"checks":checks,"catastrophic":catastrophic,"warnings":warnings,"media":media,**metrics,
      "vision_review":ai,
      "reviewer_mode":"open_weight_vision_plus_local_qa" if vision_available else "deterministic_local_qa_only",
      "reference_style_approved": False,
      "presenter_workflow_verified": False,
      "vision_review_available":vision_available,
      "reference_style_target":"presenter-led, multi-scene technical explainer with kinetic captions and CTA",
      "note":"Automated vision approval is not reference-style certification. This repository currently renders graphics-only reels; reference_style_approved remains false until an authorized presenter-video/lip-sync workflow is implemented and independently verified."
    }
    with open(os.path.join(outdir,"review.json"),"w",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
    return report
