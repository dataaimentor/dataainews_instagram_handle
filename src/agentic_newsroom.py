"""Multi-agent Data AI News newsroom. Every LLM call is local Ollama inference."""
import json, os, re
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import defaultdict
from html.parser import HTMLParser
from urllib.parse import urlparse
import requests
import yaml

class Ollama:
    def __init__(self):
        self.base=os.getenv("OLLAMA_HOST","http://127.0.0.1:11434").rstrip("/")
        self.profile=os.getenv("MODEL_PROFILE","balanced").strip().lower()
        self.catalog_path=os.getenv("MODEL_CATALOG","config/model_catalog.yaml")
        try:
            with open(self.catalog_path,encoding="utf-8") as handle:
                self.catalog=yaml.safe_load(handle) or {}
        except (OSError, yaml.YAMLError):
            self.catalog={}
        profiles=self.catalog.get("profiles",{})
        selected=profiles.get(self.profile,profiles.get("balanced",{}))
        defaults=selected.get("text_models",["qwen3:4b"])
        self.models=[m.strip() for m in os.getenv("NEWSROOM_MODELS",",".join(defaults)).split(",") if m.strip()]
        self.agent_routes=self.catalog.get("agent_routes",{})
        self.timeout=int(os.getenv("AGENT_TIMEOUT","180"))

    def model_chain(self, agent):
        configured=self.agent_routes.get(agent,[])
        if configured:
            available=set(self.models)
            chain=[model for model in configured if model in available]
            if chain:
                return chain
        return self.models

    def ask(self, agent, system, payload, schema_hint):
        prompt=(f"{system}\n\nINPUT JSON:\n{json.dumps(payload,ensure_ascii=False)}"
                f"\n\nReturn one valid JSON object only. Required shape: {schema_hint}")
        failures=[]
        for model in self.model_chain(agent):
            try:
                r=requests.post(self.base+"/api/chat",json={
                    "model":model,"stream":False,"format":"json",
                    "options":{"temperature":0.15,"num_ctx":8192,"num_predict":1200},
                    "messages":[{"role":"user","content":prompt}]},timeout=self.timeout)
                r.raise_for_status()
                raw=r.json().get("message",{}).get("content","")
                start,end=raw.find("{"),raw.rfind("}")
                if start<0 or end<start: raise ValueError("No JSON object in model response")
                data=json.loads(raw[start:end+1])
                if not isinstance(data,dict): raise ValueError("Expected JSON object")
                data["_agent"]=agent; data["_model"]=model
                print(f"[AGENT] {agent} completed with {model}")
                return data
            except Exception as exc:
                failures.append(f"{model}: {type(exc).__name__}: {exc}")
                print(f"[AGENT] {agent}: fallback after {failures[-1]}")
        raise RuntimeError(f"Agent {agent} failed on every configured open model: {' | '.join(failures)}")

def _compact(item):
    # Keep the scout prompt inside small-model context limits.
    limits={"title":220,"summary":700,"link":220,"published":40,"source":90}
    return {k:str(item.get(k,""))[:limits[k]] for k in limits}

class ArticleExtractor(HTMLParser):
    """Small standard-library extractor; never executes page scripts."""
    SKIP={"script","style","nav","footer","header","aside","form","noscript","svg"}
    def __init__(self):
        super().__init__()
        self.skip_depth=0
        self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in self.SKIP: self.skip_depth+=1
    def handle_endtag(self,tag):
        if tag in self.SKIP and self.skip_depth: self.skip_depth-=1
    def handle_data(self,data):
        value=" ".join(data.split())
        if value and not self.skip_depth and len(value)>25:
            self.parts.append(value)

def fetch_article_excerpt(url):
    """Fetch a bounded text excerpt from a public article URL for evidence review."""
    try:
        parsed=urlparse(url)
        if parsed.scheme not in ("http","https") or not parsed.netloc: return ""
        response=requests.get(url,headers={"User-Agent":"DataAINewsResearchBot/1.0 (+https://github.com/dataaimentor/dataainews_instagram_handle)"},
                              timeout=12,allow_redirects=True)
        response.raise_for_status()
        if "html" not in response.headers.get("content-type","").lower(): return ""
        parser=ArticleExtractor()
        parser.feed(response.text[:1_000_000])
        return " ".join(parser.parts)[:1800]
    except Exception as exc:
        print(f"[RESEARCH] article fetch unavailable: {type(exc).__name__}: {exc}")
        return ""

def enrich_shortlist(shortlist):
    # Bound network work to six pages per run; RSS remains the fallback evidence.
    fetched=0
    cache={}
    for candidate in shortlist[:3]:
        for source in candidate.get("sources",[])[:2]:
            if fetched>=6: break
            url=source.get("link","")
            if url not in cache:
                cache[url]=fetch_article_excerpt(url)
                fetched+=1
            source["article_excerpt"]=cache[url]
            source["article_fetch_status"]="fetched" if cache[url] else "rss_only"
    return shortlist

def load_reel_creative_brief():
    path=Path(__file__).resolve().parents[1]/"config"/"reel_creative_brief.md"
    if not path.exists():
        raise RuntimeError("Reel creative brief is missing")
    return path.read_text(encoding="utf-8")

def validate_storyboard(storyboard):
    scenes=storyboard.get("scenes") if isinstance(storyboard,dict) else None
    if not isinstance(scenes,list) or len(scenes)!=6:
        raise RuntimeError("Storyboard Director must return exactly six scenes")
    for index,scene in enumerate(scenes,1):
        if not isinstance(scene,dict) or not str(scene.get("video_prompt","")).strip():
            raise RuntimeError(f"Storyboard scene {index} is missing its standalone video prompt")
    return storyboard

def cluster_sources(items):
    """Group near-identical headlines from distinct RSS publishers."""
    groups=defaultdict(list)
    for item in items:
        words=set(re.findall(r"[a-z0-9]+",item.get("title","").lower()))
        key=" ".join(sorted(w for w in words if len(w)>3)[:9])
        groups[key or item.get("link","")].append(item)
    return [g for g in groups.values() if g]

class DataAINewsroom:
    def __init__(self):
        self.llm=Ollama()
        self.trace=[]

    def stage(self,name,system,payload,schema):
        result=self.llm.ask(name,system,payload,schema)
        self.trace.append({"agent":name,"model":result.pop("_model",None),"status":"completed"})
        result.pop("_agent",None)
        return result

    def produce(self,items):
        if not items: raise RuntimeError("No RSS items supplied")
        # Hard freshness gate: never publish an old item merely to satisfy a schedule.
        cutoff=datetime.now(timezone.utc)-timedelta(days=int(os.getenv("NEWS_MAX_AGE_DAYS","7")))
        fresh=[]
        for item in items:
            try:
                published=datetime.fromisoformat(str(item.get("published","")).replace("Z","+00:00"))
                if published.tzinfo is None: published=published.replace(tzinfo=timezone.utc)
                if published.astimezone(timezone.utc)>=cutoff: fresh.append(item)
            except Exception:
                continue
        if not fresh:
            raise RuntimeError("No RSS stories with valid publication dates inside the freshness window; fail closed.")
        # Agent 1: cluster and scout emerging stories, retaining original source records.
        clusters=cluster_sources(fresh)
        scout=self.stage("news_scout",
          "You are a technology-news desk researcher. Select up to 5 genuinely recent, specific developments in AI, data engineering, open-source models, cloud, chips, robotics or developer tools. Prefer primary-source announcements, concrete releases and material changes. Reject generic opinion, vague hype, old items and duplicate coverage. Do not invent facts. Return source_group indices and concise reason.",
          {"source_groups":[{"group_id":i,"items":[_compact(x) for x in g[:2]]} for i,g in enumerate(clusters[:15])]},
          '{"shortlist":[{"group_id":0,"topic":"...","why_now":"...","importance":1-10}]}')
        shortlist=[]
        for entry in scout.get("shortlist",[])[:5]:
            try:
                idx=int(entry["group_id"])
                if 0<=idx<len(clusters):
                    shortlist.append({"scout":entry,"sources":[_compact(x) for x in clusters[idx]]})
            except Exception: pass
        if not shortlist: raise RuntimeError("News Scout returned no valid story shortlist")
        shortlist=enrich_shortlist(shortlist)

        # Agent 2: verify evidence and explicitly label single-source stories.
        research=self.stage("source_verifier",
          "You are a rigorous technology-news fact researcher. Evaluate the supplied RSS titles, summaries, dates, URLs and fetched article excerpts. Identify corroboration across independent publishers, separate confirmed details from claims, flag missing evidence and stale items. An article excerpt is partial evidence, not proof of every claim. A single source is not corroboration. Recommend one story only if sufficiently specific and timely; do not fabricate a second source.",
          {"shortlist":shortlist},
          '{"recommended_group_id":0,"verified_facts":["..."],"unverified_claims":["..."],"source_count":1,"corroboration":"single_source|partial|multiple_sources","confidence":0.0,"caveats":["..."],"reject":false}')
        try: selected_group=int(research.get("recommended_group_id"))
        except Exception: selected_group=int(shortlist[0]["scout"]["group_id"])
        selected=next((x for x in shortlist if int(x["scout"]["group_id"])==selected_group),shortlist[0])
        # Do not trust an LLM-generated source count; derive publisher diversity from fetched records.
        actual_publishers=sorted({str(x.get("source","")).strip() for x in selected.get("sources",[]) if x.get("source")})
        research["source_count"]=len(actual_publishers)
        research["source_names"]=actual_publishers
        if len(actual_publishers)<2:
            research["corroboration"]="single_source"
        elif research.get("corroboration")=="single_source":
            research["corroboration"]="partial"
        if research.get("reject") is True or float(research.get("confidence",0))<0.55:
            # Do not manufacture a story to satisfy a schedule.
            raise RuntimeError("Source Verifier rejected all candidates or confidence was below 0.55")

        # Agent 3: independent fact-check pass against the evidence packet.
        factcheck=self.stage("fact_checker",
          "You are an adversarial fact-checker. Check every proposed fact against supplied source evidence. Remove unsupported numbers, dates, quotes, causal claims and superlatives. If the evidence is too thin, reject. Do not use outside knowledge as proof.",
          {"story":selected,"research":research},
          '{"approved":true,"safe_facts":["..."],"unsupported":["..."],"corrections":["..."],"confidence":0.0}')
        if factcheck.get("approved") is not True or float(factcheck.get("confidence",0))<0.6:
            raise RuntimeError("Fact Checker rejected the candidate")

        # Agent 4: editorial strategy chooses the audience promise and format.
        strategy=self.stage("editorial_strategist",
          "You are the editor of Data AI News. Audience: builders, data engineers, AI engineers and technical decision-makers. Turn verified facts into a useful 35-45 second explainer. Prioritize practical impact over hype. Do not add facts.",
          {"story":selected,"verified_facts":factcheck.get("safe_facts",[]),"caveats":research.get("caveats",[])},
          '{"audience":"...","angle":"...","viewer_takeaway":"...","format":"explainer|release_breakdown|impact_analysis","must_include":["..."],"must_avoid":["..."]}')
        # Agent 5: hook specialist generates a concrete non-clickbait opening.
        hooks=self.stage("hook_specialist",
          "Create five distinct, truthful opening hooks for a technology-news reel. No fake urgency, unsupported claims, generic 'this changes everything', or misleading questions. Score clarity, specificity and curiosity; select one.",
          {"title":selected["sources"][0]["title"],"angle":strategy.get("angle"),"facts":factcheck.get("safe_facts",[])},
          '{"options":[{"hook":"...","pattern":"...","score":1-10}],"selected_hook":"...","reason":"..."}')
        # Agent 6: scriptwriter produces narration plus scene intent.
        script=self.stage("scriptwriter",
          "Write a 75-100 word, 35-45 second spoken Instagram news explainer. Begin with selected hook, explain what happened, what is technically new, why builders should care and one careful takeaway. Use only verified facts. Attribute uncertain claims. End with a natural CTA. Plain spoken language, no invented quote or numbers.",
          {"story":selected,"verified_facts":factcheck.get("safe_facts",[]),"unsupported":factcheck.get("unsupported",[]),
           "strategy":strategy,"hook":hooks.get("selected_hook")},
          '{"title":"...","narration":"...","on_screen_keywords":["..."],"cta":"..."}')
        narration=" ".join(str(script.get("narration","")).split())
        if len(narration.split())<65 or len(narration.split())>115:
            raise RuntimeError(f"Scriptwriter returned invalid narration length: {len(narration.split())} words")
        # Agent 7: storyboard defines visual beats consumed by the package and QA.
        storyboard=self.stage("storyboard_director",
          "Design six clear vertical 9:16 motion-graphic scenes for a technical news reel. Each scene must communicate one beat and be visually distinct. No fake screenshots, fake product UI, fabricated charts or logos. Scene 1 hook, 2 event, 3 technical detail, 4 implications, 5 takeaway, 6 CTA. For every scene also create a standalone video-generation prompt describing subject, action, environment, camera/framing, motion, lighting, palette and 9:16 composition. Do not ask a video model to render text, brand logos, product interfaces or factual charts; use verified assets for real interfaces. Add up to two short overlay text strings and mark evidence_needed=true when a real source asset is required. Apply this brief: "+load_reel_creative_brief(),
          {"title":script.get("title"),"narration":narration,"keywords":script.get("on_screen_keywords",[]),"angle":strategy.get("angle")},
          '{"scenes":[{"number":1,"purpose":"...","visual":"...","caption":"...","visual_type":"editorial_graphic|technical_diagram|code_visual|product_evidence|cinematic_broll","video_prompt":"standalone 9:16 video prompt","overlay_text":["..."],"evidence_needed":false}]}')
        # Agent 8: pre-production editorial QA.
        editorial_qa=self.stage("editorial_qa",
          "Independently audit this reel package. Fail if claims exceed evidence, hook overpromises, script is confusing, technical context is wrong, scenes repeat, or CTA is spammy. Return actionable fixes. You are not the source verifier; challenge the complete package.",
          {"story":selected,"facts":factcheck,"strategy":strategy,"hooks":hooks,"script":script,"storyboard":storyboard},
          '{"approved":true,"score":0-10,"defects":["..."],"required_fixes":["..."]}')
        if editorial_qa.get("approved") is not True or float(editorial_qa.get("score",0))<7:
            raise RuntimeError("Editorial QA rejected the story package: "+json.dumps(editorial_qa,ensure_ascii=False))
        return {
          "story":selected["sources"][0],"all_sources":selected["sources"],
          "research":research,"factcheck":factcheck,"strategy":strategy,"hooks":hooks,
          "script":script,"narration":narration,"storyboard":storyboard,
          "editorial_qa":editorial_qa,"agent_trace":self.trace,
          "pipeline":"dataainews-agentic-newsroom-v1"
        }
