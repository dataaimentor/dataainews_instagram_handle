import os, requests

def generate_script(story):
    title=story['title']; summary=' '.join(story.get('summary','').split())
    base=os.getenv('LLM_BASE_URL','').rstrip('/'); key=os.getenv('LLM_API_KEY',''); model=os.getenv('LLM_MODEL','qwen2.5-7b-instruct')
    if base and key:
        prompt=f'''Create a 35-second Instagram tech-news explainer. Use only the supplied source details; do not invent facts. Output plain narration, 75-95 words, with hook, what happened, why it matters, cautious takeaway and CTA. Title: {title}. Source summary: {summary}. Source URL: {story['link']}'''
        try:
            r=requests.post(base+'/chat/completions',headers={'Authorization':'Bearer '+key},json={'model':model,'messages':[{'role':'user','content':prompt}],'temperature':0.4},timeout=90); r.raise_for_status()
            return r.json()['choices'][0]['message']['content'].strip()
        except Exception as e: print('LLM unavailable; using safe fallback:',e)
    return f"Here is a development worth watching. {title}. {summary[:450]} Read the original report before drawing conclusions. This could matter to people building with data, AI and cloud technology. Follow Data AI News for clear, source-linked updates."
