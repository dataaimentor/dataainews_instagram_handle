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
    models=[m.strip() for m in os.getenv("REVIEW_MODELS",os.getenv("REVIEW_MODEL","")).split(",") if m.strip()]
    if not (base and key and models):
        return None
    import base64, requests
    prompt=(
      "Act as a strict Instagram Reels creative director and fact-checking reviewer. "
      "Target style: kinetic opening hook, presenter/context, multiple distinct technical visuals, "
      "screen/UI demonstrations, readable timed captions, practical takeaway and CTA. "
      "A single poster with zoom is unacceptable. Score visual variety, hook, pacing, readability, "
      "narrative and factual grounding. Return JSON only: "
      "{approved:boolean,score:0-10,defects:[...],fixes:[...]}. "
      f"Story: {story.get('title')} Source: {story.get('link')} Narration: {script} "
      f"Metadata: {json.dumps(media)} Metrics: {json.dumps(metrics)}"
    )
    images=[]
    for path in frames[:6]:
        with open(path,"rb") as f:
            images.append(base64.b64encode(f.read()).decode())
    api_root=base[:-3] if base.endswith("/v1") else base
    failures=[]
    for model in models:
        try:
            response=requests.post(api_root+"/api/chat",
              headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},
              json={"model":model,"stream":False,"format":"json",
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
    raise RuntimeError("All configured vision-review models failed: "+" | ".join(failures))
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
    approved=all(checks.values()) and (ai is None or (ai.get("approved") is True and float(ai.get("score",0))>=7))
    report={
      "approved":approved,"checks":checks,"media":media,**metrics,
      "vision_review":ai,
      "reviewer_mode":"open_weight_vision_endpoint_plus_local_qa" if ai is not None else "local_media_qa_only",
      "reference_style_target":"presenter-led, multi-scene technical explainer with kinetic captions and CTA",
      "note":"Without an explicitly configured vision endpoint this is automated media QA, not semantic AI vision review. The pipeline fails closed on technical or visual-diversity checks."
    }
    with open(os.path.join(outdir,"review.json"),"w",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
    return report
