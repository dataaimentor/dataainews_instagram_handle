import yaml

def rank_items(items, limit=5):
    keywords=[x.lower() for x in yaml.safe_load(open('config/topics.yaml',encoding='utf-8')).get('keywords',[])]
    seen=set(); ranked=[]
    for item in items:
        key=item['link'].split('?')[0].rstrip('/')
        if key in seen: continue
        seen.add(key)
        hay=(item['title']+' '+item['summary']).lower()
        score=sum(2 for k in keywords if k in hay)+len(item.get('topics',[]))
        if item['title']: ranked.append((score,item))
    return [x[1] for x in sorted(ranked,key=lambda x:(x[0],x[1].get('published','')),reverse=True)[:limit]]
