import os, sys, json, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datetime import datetime, timezone
from src.news_fetcher import fetch_items
from src.news_ranker import rank_items
from src.script_generator import generate_script
from src.voice_generator import generate_voice
from src.reel_renderer import render

def slug(s): return re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')[:55] or 'news-update'

def main():
    items=rank_items(fetch_items(),int(os.getenv('MAX_STORIES','3')))
    if not items: raise SystemExit('No RSS stories found; check configured feed URLs.')
    day=datetime.now(timezone.utc).strftime('%Y-%m-%d')
    for story in items:
        script=generate_script(story)
        folder=f"archive/{day}-{slug(story['title'])}"
        if os.path.exists(folder+'/reel.mp4'):
            print('Already archived; skipping:',folder); continue
        os.makedirs(folder,exist_ok=True)
        with open(folder+'/script.txt','w',encoding='utf-8') as f:f.write(script+'\n')
        with open(folder+'/sources.json','w',encoding='utf-8') as f:json.dump(story,f,ensure_ascii=False,indent=2)
        voice=generate_voice(script,folder)
        render(story,script,folder,voice)
        print('Archived:',folder)
if __name__=='__main__': main()
