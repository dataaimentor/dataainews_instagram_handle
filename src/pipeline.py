from __future__ import annotations
import json, os, re, sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
import feedparser, requests
from bs4 import BeautifulSoup
from carousel_render import render_carousel
from video_renderer import build_video
ROOT=Path(__file__).resolve().parents[1]
FEEDS=['https://cloud.google.com/feeds/blog.xml','https://aws.amazon.com/blogs/aws/feed/','https://aws.amazon.com/blogs/machine-learning/feed/','https://azure.microsoft.com/en-us/blog/feed/','https://www.snowflake.com/blog/feed/','https://www.databricks.com/blog/feed','https://huggingface.co/blog/feed.xml','https://news.mit.edu/rss/topic/artificial-intelligence2','https://www.infoq.com/feed/','https://www.salesforce.com/news/feed/','https://www.nvidia.com/en-us/news/feed/']
TOPICS=re.compile(r'\b(data engineering|AI|artificial intelligence|cloud|database|analytics|machine learning|LLM|agent|GPU|infrastructure|MCP|lakehouse|warehouse|security|Apache Spark|Databricks)\b',re.I)
class PipelineError(RuntimeError): pass
def parse_dt(raw):
 try:
  d=parsedate_to_datetime(raw) if ',' in str(raw) else datetime.fromisoformat(str(raw).replace('Z','+00:00'))
  return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
 except Exception: return None
def text_from(html_text,fallback):
 soup=BeautifulSoup(html_text,'html.parser')
 for n in soup(['script','style','nav','footer','header','aside','noscript','svg']): n.decompose()
 node=soup.find('article') or soup.find('main') or soup.body or soup
 text=re.sub(r'\s+',' ',node.get_text(' ',strip=True)).strip()
 return (text if len(text)>250 else re.sub(r'\s+',' ',fallback).strip())[:6500]
def candidates(now):
 found=[]
 for feed_url in FEEDS:
  try:
   feed=feedparser.parse(feed_url)
   for e in feed.entries:
    title=(e.get('title') or '').strip(); url=(e.get('link') or '').split('#')[0]; pub=e.get('published') or e.get('updated') or ''
    dt=parse_dt(pub); summary=re.sub(r'<[^>]+>',' ',e.get('summary','')).strip()
    if not title or not url.startswith('https://') or not dt or not now-timedelta(hours=48)<=dt<=now+timedelta(minutes=5) or not TOPICS.search(title+' '+summary): continue
    found.append({'title':title,'url':url,'published':pub,'source_name':urlparse(url).netloc.removeprefix('www.'),'summary':summary[:2000]})
  except Exception as ex: print('RSS warning',feed_url,str(ex)[:100],file=sys.stderr)
 unique=[]; seen=set()
 for item in sorted(found,key=lambda x:parse_dt(x['published']) or datetime.min.replace(tzinfo=timezone.utc),reverse=True):
  if item['url'] in seen: continue
  seen.add(item['url'])
  try:
   r=requests.get(item['url'],timeout=18,headers={'User-Agent':'DataAINewsBot/1.0'})
   if r.status_code<400 and r.url.startswith('https://'):
    body=text_from(r.text,item['summary'])
    if len(body)>250: item['source_text']=body; unique.append(item)
  except requests.RequestException: continue
  if len(unique)>=40: break
 return unique
def history():
 p=ROOT/'history'/'posted_urls.json'
 return json.loads(p.read_text()) if p.exists() else {'urls':[],'dates':[]}
def reel_history():
 p=ROOT/'history'/'reel_sources.json'
 return json.loads(p.read_text()) if p.exists() else {'urls':[],'titles':[]}
def carousel_history():
 p=ROOT/'history'/'carousel_sources.json'
 return json.loads(p.read_text()) if p.exists() else {'urls':[]}
def title_key(value):
 return re.sub(r'[^a-z0-9]+',' ',str(value).lower()).strip()
def overlaps_reel_story(candidate, titles):
 from difflib import SequenceMatcher
 key=title_key(candidate)
 if not key: return False
 return any(SequenceMatcher(None,key,title_key(old)).ratio() >= 0.72 for old in titles if old)
def load_creative_brief():
 p=ROOT/'config'/'carousel_creative_brief.md'
 if not p.exists(): raise PipelineError('Carousel creative brief is missing.')
 return p.read_text(encoding='utf-8')
def ollama_select(items,date_str):
 models=[x.strip() for x in os.getenv("CAROUSEL_MODELS","qwen3:4b,granite3.3:2b,phi4-mini:3.8b").split(",") if x.strip()]
 if not models: raise PipelineError("No local open models configured.")
 # Keep the prompt within realistic context limits on CPU runners.
 compact=[{k:c.get(k) for k in ("title","url","published","source_name")} | {"source_text":c.get("source_text","")[:1800]} for c in items[:12]]
 prompt='''You are the editor and visual director of Data AI News. Select exactly 8 distinct, recent stories from supplied VERIFIED article text. Do not invent facts, figures, quotes, dates, capabilities or source claims. Attribute company claims and allegations. Return JSON only with date, cover_subtitle, cover_concept, stories. The cover_concept must describe a genuinely distinct visual concept and composition, not just a headline swap. Each story: category, headline <=40 chars, summary <=180 chars, summary_evidence exact contiguous quote, bullets array of exactly 3 points <=95 chars, bullet_evidence exact quotes array of 3, visual_type one of flow, comparison, timeline, architecture, dashboard, quote, map, cards, bullets, ecosystem, why_it_matters <=120 chars, source_name, source_url exactly from candidate, optional stat_value/stat_label/stat_evidence. Use a purposeful different visual_type across adjacent stories when suitable. A statistic is valid only with exact evidence containing its number. If fewer than eight good distinct stories, return stories: [].'''
 prompt += "\nVISUAL CREATIVE BRIEF:\n"+load_creative_brief()
 prompt += '\nDATE: '+date_str+'\nCANDIDATES:\n'+json.dumps(compact,ensure_ascii=False)
 failures=[]
 for model in models:
  try:
   response=requests.post(os.getenv("OLLAMA_HOST","http://127.0.0.1:11434").rstrip("/")+"/api/chat",
    json={"model":model,"stream":False,"format":"json","options":{"temperature":0.1,"num_ctx":16384,"num_predict":5000},
          "messages":[{"role":"user","content":prompt}]},timeout=int(os.getenv("CAROUSEL_AGENT_TIMEOUT","300")))
   response.raise_for_status()
   raw=response.json().get("message",{}).get("content","").strip()
   left,right=raw.find("{"),raw.rfind("}")
   if left<0 or right<left: raise ValueError("Model did not return a JSON object")
   data=json.loads(raw[left:right+1])
   if not isinstance(data,dict): raise ValueError("Expected JSON object")
   data["_model_used"]=model
   print("Carousel editor model:",model)
   return data
  except Exception as exc:
   failures.append(f"{model}: {type(exc).__name__}: {exc}")
   print("Carousel model fallback:",failures[-1],file=sys.stderr)
 raise PipelineError("All local model candidates failed: "+" | ".join(failures))
def validate(data,items,old,date_str):
 stories=data.get('stories',[])
 if len(stories)<8: raise PipelineError(f'Only {len(stories)} verified stories. Minimum is 8; nothing generated/published.')
 if len(stories)!=8: raise PipelineError('Exactly eight stories required.')
 allowed={x['url']:x for x in items}; seen=set()
 for i,s in enumerate(stories,1):
  url=s.get('source_url'); c=allowed.get(url)
  if not c or url in old or url in seen: raise PipelineError(f'Story {i}: invalid or previously posted source.')
  seen.add(url); source=c['source_text']
  if not s.get('headline') or len(s['headline'])>40: raise PipelineError(f'Story {i}: headline exceeds 40 characters or is missing.')
  for key,lim in [('summary',180),('why_it_matters',120)]:
   if not s.get(key) or len(s[key])>lim: raise PipelineError(f'Story {i}: invalid {key}.')
  bullets=s.get('bullets',[]); evidence=s.get('bullet_evidence',[])
  if len(bullets)!=3 or any(not b or len(b)>95 for b in bullets): raise PipelineError(f'Story {i}: three concise bullets required.')
  if s.get('visual_type') not in ('flow','comparison','timeline','architecture','dashboard','quote','map','cards','bullets','ecosystem'): raise PipelineError(f'Story {i}: unsupported visual type.')
  if not s.get('summary_evidence') or s['summary_evidence'].casefold() not in source.casefold(): raise PipelineError(f'Story {i}: summary is not source-grounded.')
  if len(evidence)!=3 or any(not q or q.casefold() not in source.casefold() for q in evidence): raise PipelineError(f'Story {i}: bullet evidence missing.')
  dt=parse_dt(c['published'])
  if not dt or not datetime.now(timezone.utc)-timedelta(hours=48)<=dt<=datetime.now(timezone.utc)+timedelta(minutes=5): raise PipelineError(f'Story {i}: publication date outside 48 hours.')
  s['date']=dt.astimezone(ZoneInfo('Asia/Kolkata')).strftime('%d %b %Y').upper(); s['source_name']=s.get('source_name') or c['source_name']
  stat=s.get('stat_value')
  if stat:
   evidence=s.get('stat_evidence','')
   if not evidence or evidence.casefold() not in source.casefold() or not s.get('stat_label'): raise PipelineError(f'Story {i}: statistic lacks evidence/label.')
   nums=re.findall(r'\d+(?:\.\d+)?',str(stat)); cited=re.findall(r'\d+(?:\.\d+)?',evidence)
   if any(n not in cited for n in nums): raise PipelineError(f'Story {i}: statistic number unsupported.')
  s['stat']=str(stat) if stat else None; s['stat_label']=s.get('stat_label') if stat else None
 return {'date':date_str,'cover_subtitle':data.get('cover_subtitle',''),'cover_concept':data.get('cover_concept',''),'stories':stories}
def make_caption(data):
 label=datetime.fromisoformat(data['date']).strftime('%d %B %Y')
 lines=[f'Data AI News | {label}','']+[f'{i}. {s["headline"]}' for i,s in enumerate(data['stories'][:4],1)]+['','Follow @dataaimentor for practical Data & AI updates.','','#TechNews #ArtificialIntelligence #DataEngineering #CloudComputing #TechUpdates']
 text='\n'.join(lines)
 if len([x for x in lines if re.match(r'^\d+\. ',x)])!=4 or len(re.findall(r'(?<!\w)#[\w]+',text))!=5: raise PipelineError('Caption validation failed.')
 return text
def run():
 now=datetime.now(timezone.utc); date_str=now.astimezone(ZoneInfo('Asia/Kolkata')).date().isoformat(); hist=history()
 reels=reel_history(); carousel_sources=carousel_history()
 blocked_urls=set(hist.get('urls',[])) | set(reels.get('urls',[])) | set(carousel_sources.get('urls',[]))
 reel_titles=reels.get('titles',[])
 candidates=[c for c in candidates_now(now)
             if c['url'] not in blocked_urls and not overlaps_reel_story(c['title'],reel_titles)]
 if len(candidates)<8: raise PipelineError(f'Only {len(candidates)} fresh verified stories; threshold is 8.')
 selected=ollama_select(candidates,date_str)
 edition=validate(selected,candidates,set(hist.get('urls',[])),date_str)
 edition['editor_model']=selected.get('_model_used','unknown')
 out=ROOT/'published'/date_str; out.mkdir(parents=True,exist_ok=True)
 (out/'edition.json').write_text(json.dumps(edition,ensure_ascii=False,indent=2))
 caption=make_caption(edition)
 (out/'caption.md').write_text(caption+'\n')
 (out/'caption.txt').write_text(caption+'\n')
 (out/'video_caption.txt').write_text(f'Data AI News | {datetime.fromisoformat(date_str).strftime("%d %B %Y")}\n\nToday’s tech headlines in under 40 seconds.\n\n#TechNews #ArtificialIntelligence #DataEngineering #CloudComputing #TechUpdates\n')
 links='\n'.join(f'{i}. **{s["source_name"]}** — [{s["headline"]}]({s["source_url"]})' for i,s in enumerate(edition['stories'],1))
 (out/'sources.md').write_text(f'# Sources · {date_str}\n\n{links}\n')
 slides=render_carousel(out/'edition.json',out)
 if len(slides)!=10: raise PipelineError('Expected 10 carousel slides.')
 video=build_video(out/'edition.json',out/'video')
 if not Path(video).exists() or Path(video).stat().st_size<100000: raise PipelineError('MP4 generation failed.')
 # Persist evening edition sources regardless of whether Instagram publishing is enabled.
 p=ROOT/'history'/'carousel_sources.json'; p.parent.mkdir(parents=True,exist_ok=True)
 h=json.loads(p.read_text()) if p.exists() else {'urls':[]}
 h['urls']=sorted(set(h.get('urls',[])) | {s['source_url'] for s in edition['stories']})
 p.write_text(json.dumps(h,indent=2))
 manifest={
  'date':date_str,'account':{'username':'dataainews','id':'17841425177826289'},
  'dimensions':{'width':1080,'height':1350,'aspect_ratio':'4:5'},
  'slides':[{'file':p.name,'order':i+1,'bytes':p.stat().st_size,'stories':[edition['stories'][i-1]['source_url']] if 1<=i<=8 else []}
            for i,p in enumerate(slides)],
  'sources':[{'headline':s['headline'],'url':s['source_url'],'publisher':s['source_name']} for s in edition['stories']],
  'logo_asset':'assets/data-ai-news-logo.jpeg','editor_model':edition['editor_model'],
  'validation':{'slide_count':len(slides),'all_jpeg':all(p.suffix.lower()=='.jpg' for p in slides),
                'all_under_8mb':all(p.stat().st_size<8*1024*1024 for p in slides)}
 }
 if not manifest['validation']['all_jpeg'] or not manifest['validation']['all_under_8mb']: raise PipelineError('Slide file validation failed.')
 (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
 print('Created 10 slides and video:',video); return out
# Keep helper name distinct from the run() local variable.
def candidates_now(now): return candidates(now)
if __name__=='__main__':
 try: run()
 except PipelineError as exc: print('BLOCKED:',exc,file=sys.stderr); sys.exit(2)
