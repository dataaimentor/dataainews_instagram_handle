import os, sys, json, re, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datetime import datetime, timezone
from src.news_fetcher import fetch_items
from src.news_ranker import rank_items
from src.script_generator import generate_script
from src.voice_generator import generate_voice
from src.reel_renderer import render
from src.review_agent import review_reel

def slug(s):
    return re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')[:55] or 'news-update'

def main():
    items=rank_items(fetch_items(),1)
    if not items:
        raise SystemExit('No RSS stories found; check configured feed URLs.')
    story=items[0]
    day=datetime.now(timezone.utc).strftime('%Y-%m-%d')
    name=f"{day}-{slug(story['title'])}"
    final_folder=Path("archive")/name
    if (final_folder/'reel.mp4').exists():
        print('Daily reel already exists; idempotent skip:',final_folder)
        return
    max_attempts=int(os.getenv('MAX_REVIEW_ATTEMPTS','3'))
    feedback=None
    last_report=None
    work=Path("work")/f"{name}-attempt-1"
    for attempt in range(1,max_attempts+1):
        work=Path("work")/f"{name}-attempt-{attempt}"
        if work.exists(): shutil.rmtree(work)
        work.mkdir(parents=True)
        script=generate_script(story,feedback=feedback)
        (work/'script.txt').write_text(script+'\n',encoding='utf-8')
        (work/'sources.json').write_text(json.dumps(story,ensure_ascii=False,indent=2),encoding='utf-8')
        voice=generate_voice(script,str(work))
        video=render(story,script,str(work),voice)
        last_report=review_reel(video,story,script,str(work))
        last_report['attempt']=attempt
        (work/'review.json').write_text(json.dumps(last_report,ensure_ascii=False,indent=2),encoding='utf-8')
        print('Quality review:',json.dumps(last_report,ensure_ascii=False))
        if last_report.get('approved') is True:
            final_folder.parent.mkdir(parents=True,exist_ok=True)
            if final_folder.exists(): shutil.rmtree(final_folder)
            shutil.move(str(work),str(final_folder))
            print('APPROVED:',final_folder)
            return
        feedback='; '.join(last_report.get('fixes',[]) + last_report.get('defects',[])) or json.dumps(last_report.get('checks',{}))
        print(f"Attempt {attempt}/{max_attempts} failed; regenerating with feedback.")
    rejected=Path('archive')/'rejected'/name
    rejected.parent.mkdir(parents=True,exist_ok=True)
    if rejected.exists(): shutil.rmtree(rejected)
    if work.exists(): shutil.move(str(work),str(rejected))
    raise SystemExit(f"Quality gate did not approve the reel after {max_attempts} attempts. Nothing was published. Report: {rejected/'review.json'}")

if __name__=='__main__':
    main()
