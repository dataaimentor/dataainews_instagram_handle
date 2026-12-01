import feedparser
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import yaml

def fetch_items(config_path='config/sources.yaml', limit=30):
    cfg=yaml.safe_load(open(config_path, encoding='utf-8'))
    found=[]
    for source in cfg.get('sources', []):
        feed=feedparser.parse(source['url'])
        for e in feed.entries[:limit]:
            link=e.get('link','')
            if not link: continue
            raw=e.get('published') or e.get('updated') or ''
            try: published=parsedate_to_datetime(raw).astimezone(timezone.utc).isoformat()
            except Exception: published=''
            found.append({'title':e.get('title','').strip(),'link':link,'summary':e.get('summary','')[:1200], 'published':published,'source':source['name'],'topics':source.get('topics',[])})
    return found
