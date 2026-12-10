import feedparser
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import yaml

def _published_utc(entry):
    for field in ("published_parsed","updated_parsed"):
        parsed=entry.get(field)
        if parsed:
            try: return datetime(*parsed[:6],tzinfo=timezone.utc).isoformat()
            except Exception: pass
    for field in ("published","updated"):
        raw=entry.get(field) or ""
        if not raw: continue
        try:
            value=parsedate_to_datetime(raw)
            if value.tzinfo is None: value=value.replace(tzinfo=timezone.utc)
            return value.astimezone(timezone.utc).isoformat()
        except Exception:
            try:
                value=datetime.fromisoformat(raw.replace("Z","+00:00"))
                if value.tzinfo is None: value=value.replace(tzinfo=timezone.utc)
                return value.astimezone(timezone.utc).isoformat()
            except Exception: pass
    return ""

def fetch_items(config_path="config/sources.yaml", limit=30):
    with open(config_path,encoding="utf-8") as handle:
        cfg=yaml.safe_load(handle) or {}
    found=[]
    for source in cfg.get("sources",[]):
        try:
            feed=feedparser.parse(source["url"])
            if getattr(feed,"bozo",False):
                print(f"RSS warning for {source['name']}: {getattr(feed,'bozo_exception','unknown')}")
            for entry in feed.entries[:limit]:
                link=entry.get("link","")
                if not link: continue
                found.append({
                  "title":entry.get("title","").strip(),"link":link,
                  "summary":entry.get("summary","")[:1200],
                  "published":_published_utc(entry),"source":source["name"],
                  "topics":source.get("topics",[])
                })
        except Exception as exc:
            print(f"RSS source unavailable ({source.get('name','unknown')}): {type(exc).__name__}: {exc}")
    return found
