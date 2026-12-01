"""Independent post-render reel reviewer: media checks + optional vision-model critique."""
import os, json, base64, subprocess
from pathlib import Path
from PIL import Image, ImageChops

def probe(path):
    raw=subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',path],text=True)
    return json.loads(raw)

def sample_frames(video, outdir):
    paths=[]
    for i,sec in enumerate((1, max(2,4), max(3,8))):
        p=os.path.join(outdir,f'review_frame_{i}.jpg')
        subprocess.run(['ffmpeg','-y','-ss',str(sec),'-i',video,'-frames:v','1','-vf','scale=360:-1',p],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if os.path.exists(p): paths.append(p)
    return paths

def frame_diversity(paths):
    if len(paths)<2: return 0.0
    imgs=[Image.open(p).convert('RGB') for p in paths]
    diffs=[]
    for a,b in zip(imgs,imgs[1:]):
        d=ImageChops.difference(a,b)
        diffs.append(sum(d.convert('L').getdata())/(d.width*d.height*255))
    return round(sum(diffs)/len(diffs),4)

def vision_review(story, script, frames, media, diversity):
    base=os.getenv('REVIEW_BASE_URL') or os.getenv('LLM_BASE_URL','')
    key=os.getenv('REVIEW_API_KEY') or os.getenv('LLM_API_KEY','')
    model=os.getenv('REVIEW_MODEL','')
    if not (base and key and model): return None
    import requests
    content=[{"type":"text","text":(
      "You are an independent senior Instagram Reels creative director and fact-checking reviewer. "
      "Assess this generated reel using the sampled frames, story and narration. Compare against this target: "
      "0-3s kinetic hook; presenter/context segment; multiple distinct technical visuals/screenshots/diagrams; "
      "rapid but readable captions; presenter takeaway; CTA. A single static poster with zoom is NOT acceptable. "
      "Score hook, visual variety, pacing, typography/readability, narrative, factual grounding and overall quality 0-10. "
      "Identify concrete defects. Return ONLY JSON: {approved:boolean,score:0-10,defects:[...],fixes:[...],scene_plan:[...]}\n"
      f"Story: {story.get('title')}\nSource: {story.get('link')}\nNarration: {script}\n"
      f"Technical metadata: {json.dumps(media)}\nFrame diversity metric: {diversity}"
    )}]
    for p in frames:
        with open(p,'rb') as f: enc=base64.b64encode(f.read()).decode()
        content.append({"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+enc}})
    r=requests.post(base.rstrip('/')+'/chat/completions',
      headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},
      json={'model':model,'temperature':0.1,'messages':[{'role':'user','content':content}]},timeout=120)
    r.raise_for_status()
    txt=r.json()['choices'][0]['message']['content']
    start=txt.find('{'); end=txt.rfind('}')
    if start<0 or end<start: raise ValueError('Reviewer did not return JSON')
    return json.loads(txt[start:end+1])

def review_reel(video, story, script, outdir):
    data=probe(video)
    streams=data.get('streams',[])
    v=next((s for s in streams if s.get('codec_type')=='video'),{})
    a=next((s for s in streams if s.get('codec_type')=='audio'),None)
    duration=float(data.get('format',{}).get('duration',0))
    frames=sample_frames(video,outdir)
    diversity=frame_diversity(frames)
    checks={
      'vertical_9_16': bool(v and int(v.get('width',0))==1080 and int(v.get('height',0))==1920),
      'duration_25_to_50_sec': 25<=duration<=50,
      'has_audio': a is not None,
      'multiple_distinct_scenes': diversity>=0.035,
      'captions_present': os.path.exists(os.path.join(outdir,'captions.ass'))
    }
    ai=vision_review(story,script,frames,{'duration':duration,'width':v.get('width'),'height':v.get('height'),'has_audio':a is not None},diversity)
    # AI review is additive; deterministic gates still apply.
    approved=all(checks.values()) and (ai is None or (ai.get('approved') is True and float(ai.get('score',0))>=7))
    report={'approved':approved,'checks':checks,'duration_seconds':round(duration,2),'frame_diversity':diversity,'vision_review':ai,
            'reviewer_mode':'vision_llm_plus_media_checks' if ai is not None else 'media_checks_only',
            'note':'Configure REVIEW_BASE_URL, REVIEW_API_KEY and REVIEW_MODEL for independent multimodal AI critique.'}
    with open(os.path.join(outdir,'review.json'),'w',encoding='utf-8') as f: json.dump(report,f,indent=2)
    return report
