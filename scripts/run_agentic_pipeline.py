import os,sys,json,shutil,time,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from datetime import datetime,timezone
from src.news_fetcher import fetch_items
from src.internet_news_agent import discover_public_news
from src.instagram_research_agent import fetch_public_professional_account_signals
from src.news_ranker import rank_items
from src.agentic_newsroom import DataAINewsroom
from src.voice_generator import generate_voice
from src.reel_renderer import render
from src.review_agent import review_reel

def slug(s): return re.sub(r"[^a-z0-9]+","-",s.lower()).strip("-")[:55] or "news-update"

def main():
    raw=fetch_items()
    # Public Instagram account metadata is a trend signal only; it never becomes news evidence.
    ig_signals=fetch_public_professional_account_signals()
    trend_terms=[]
    for signal in ig_signals:
        caption=signal.get("caption","")
        hashtags=re.findall(r"#([A-Za-z][A-Za-z0-9_]{2,40})",caption)
        words=[w for w in re.findall(r"[A-Za-z][A-Za-z0-9.-]{3,30}",caption)
               if w.lower() not in {"this","that","with","from","have","your","about","what","when","will","just","more","into","their","they","them","than","then","today","video","reel","post"}]
        for term in hashtags + words[:2]:
            if term.lower() not in {x.lower() for x in trend_terms}:
                trend_terms.append(term)
            if len(trend_terms)>=3: break
        if len(trend_terms)>=3: break
    # Internet discovery agent searches fresh stories and uses Instagram trends to shape query expansion.
    raw.extend(discover_public_news(extra_queries=trend_terms))
    ranked=rank_items(raw,limit=int(os.getenv("NEWSROOM_MAX_ITEMS","35")))
    if not ranked: raise SystemExit("No fresh RSS stories; fail closed.")
    newsroom=DataAINewsroom()
    package=newsroom.produce(ranked)
    story=package["story"]; script=package["narration"]
    day=datetime.now(timezone.utc).strftime("%Y-%m-%d")
    folder=f"archive/{day}-{slug(story['title'])}"
    os.makedirs(folder,exist_ok=True)
    with open(folder+"/newsroom.json","w",encoding="utf-8") as f: json.dump(package,f,ensure_ascii=False,indent=2)
    with open(folder+"/script.txt","w",encoding="utf-8") as f: f.write(script+"\n")
    with open(folder+"/sources.json","w",encoding="utf-8") as f: json.dump(package["all_sources"],f,ensure_ascii=False,indent=2)
    voice=generate_voice(script,folder)
    if not voice or not os.path.exists(voice): raise SystemExit("Kokoro voice generation failed.")
    attempts=max(1,min(3,int(os.getenv("MAX_RENDER_ATTEMPTS","3"))))
    for attempt in range(1,attempts+1):
        out=os.path.join(folder,f"attempt_{attempt}"); os.makedirs(out,exist_ok=True)
        os.environ["RENDER_VARIANT"]=str(attempt-1)
        video=render(story,script,out,voice)
        try: report=review_reel(video,story,script,out)
        except Exception as exc: report={"approved":False,"review_error":repr(exc)}
        report["editorial_qa"]=package["editorial_qa"]
        report["agent_trace"]=package["agent_trace"]
        with open(out+"/review.json","w",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
        print("Media QA:",json.dumps(report,ensure_ascii=False))
        if report.get("approved") is True:
            shutil.copy2(video,folder+"/reel.mp4")
            shutil.copy2(out+"/captions.ass",folder+"/captions.ass")
            shutil.copy2(out+"/review.json",folder+"/review.json")
            with open(folder+"/APPROVED","w") as f: f.write("Editorial and media QA passed.\n")
            output=os.getenv("GITHUB_OUTPUT")
            if output:
                with open(output,"a") as f: f.write(f"archive_dir={folder}\n")
            # Persist selected source URLs so the evening carousel can avoid morning reel topics.
            history_path=Path("history/reel_sources.json")
            history_path.parent.mkdir(parents=True,exist_ok=True)
            history=json.loads(history_path.read_text()) if history_path.exists() else {"urls":[]}
            urls={story.get("link","")}
            urls.update(x.get("link","") for x in package.get("all_sources",[]))
            history["urls"]=sorted(set(history.get("urls",[])) | {u for u in urls if u})
            titles={story.get("title","")}
            titles.update(x.get("title","") for x in package.get("all_sources",[]))
            history["titles"]=sorted(set(history.get("titles",[])) | {t for t in titles if t})
            history_path.write_text(json.dumps(history,indent=2))
            print("APPROVED:",folder); return
        time.sleep(2)
    raise SystemExit(f"Media QA rejected reel after {attempts} attempts; nothing will be published: {folder}")

if __name__=="__main__": main()
