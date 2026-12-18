import os, sys, json, re, shutil, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datetime import datetime, timezone
from src.caption_generator import build_reel_caption
from src.carousel_pipeline import (date_label, filter_unused, ist_today,
                                   load_history, record_used, save_history)
from src.news_fetcher import fetch_items
from src.news_ranker import rank_items
from src.render_carousel import render_reel_cover
from src.script_generator import generate_script
from src.voice_generator import generate_voice
from src.reel_renderer import render
from src.review_agent import review_reel

def slug(s):
    return re.sub(r"[^a-z0-9]+","-",s.lower()).strip("-")[:55] or "news-update"

def main():
    max_stories=int(os.getenv("MAX_STORIES","1"))
    max_attempts=max(1,min(3,int(os.getenv("MAX_RENDER_ATTEMPTS","3"))))
    history=load_history()
    items=filter_unused(rank_items(fetch_items(),max(max_stories*10,10),
                        exclude_links=history.get("used_links",[])),history)[:max_stories]
    if not items:
        raise SystemExit("No fresh, unused RSS stories found; fail closed and do not publish.")
    day=ist_today()
    story=items[0]
    script=generate_script(story)
    if not script or len(script.split())<55:
        raise SystemExit("Narration script is too short or missing; refusing to create a low-quality reel.")
    folder=f"archive/{day}-{slug(story['title'])}"
    os.makedirs(folder,exist_ok=True)
    with open(folder+"/script.txt","w",encoding="utf-8") as f:
        f.write(script+"\n")
    with open(folder+"/sources.json","w",encoding="utf-8") as f:
        json.dump(story,f,ensure_ascii=False,indent=2)
    voice=generate_voice(script,folder)
    if not voice or not os.path.exists(voice):
        raise SystemExit("Voice generation failed; no silent reel will be produced.")
    best_report=None
    for attempt in range(1,max_attempts+1):
        attempt_dir=os.path.join(folder,f"attempt_{attempt}")
        os.makedirs(attempt_dir,exist_ok=True)
        print(f"Render/review attempt {attempt}/{max_attempts}")
        os.environ["RENDER_VARIANT"] = str(attempt - 1)
        video=render(story,script,attempt_dir,voice)
        try:
            report=review_reel(video,story,script,attempt_dir)
        except Exception as exc:
            report={"approved":False,"review_error":f"{type(exc).__name__}: {exc}",
                    "checks":{"review_completed":False},"attempt":attempt}
            with open(os.path.join(attempt_dir,"review.json"),"w",encoding="utf-8") as f:
                json.dump(report,f,ensure_ascii=False,indent=2)
        print("Quality review:",json.dumps(report,ensure_ascii=False))
        if report["approved"]:
            shutil.copy2(video,os.path.join(folder,"reel.mp4"))
            shutil.copy2(os.path.join(attempt_dir,"captions.ass"),os.path.join(folder,"captions.ass"))
            shutil.copy2(os.path.join(attempt_dir,"review.json"),os.path.join(folder,"review.json"))
            with open(os.path.join(folder,"caption.txt"),"w",encoding="utf-8") as f:
                f.write(build_reel_caption(story,date_label(day))+"\n")
            render_reel_cover(story,os.path.join(folder,"cover.jpg"))
            record_used(history,[story],day,kind="reel")
            save_history(history)
            print("APPROVED:",folder)
            output_path=os.getenv("GITHUB_OUTPUT")
            if output_path:
                with open(output_path,"a",encoding="utf-8") as output:
                    output.write(f"archive_dir={folder}\n")
            return
        # Retry with a clean independent render. Do not publish an unapproved reel.
        time.sleep(2)
    rejected=f"archive/rejected/{day}-{slug(story['title'])}"
    os.makedirs("archive/rejected",exist_ok=True)
    with open(os.path.join(folder,"final_review.json"),"w",encoding="utf-8") as f:
        json.dump({"approved":False,"attempts":max_attempts,"last_review":best_report},f,ensure_ascii=False,indent=2)
    if os.path.exists(rejected):
        shutil.rmtree(rejected)
    shutil.move(folder,rejected)
    raise SystemExit(f"Quality gate rejected reel after {max_attempts} attempts. No publishing permitted: {rejected}")

if __name__=="__main__":
    main()
