import re, textwrap

def make_ass(script, duration, output_path):
    """Create readable phrase-level animated subtitle events, spread over narration duration."""
    phrases=[x.strip() for x in re.split(r'(?<=[.!?])\s+',script) if x.strip()]
    if not phrases: phrases=[script.strip()]
    weights=[max(1,len(p.split())) for p in phrases]
    total=sum(weights) or 1
    def stamp(t):
        cs=int(round(t*100)); h=cs//360000; m=(cs%360000)//6000; s=(cs%6000)//100
        return f'{h}:{m:02d}:{s:02d}.{cs%100:02d}'
    header='''[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\nStyle: Default,DejaVu Sans,58,&H00FFFFFF,&H0000FFFF,&H00102030,&H99071426,1,0,0,0,100,100,0,0,1,3,1,2,90,90,300,1\n\n[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n'''
    cursor=0.0; events=[]
    for phrase,w in zip(phrases,weights):
        span=duration*w/total
        safe='\\\\N'.join(textwrap.wrap(phrase, width=28, break_long_words=False, break_on_hyphens=False)[:2])
        safe=safe.replace('{','(').replace('}',')').replace('\\','')
        events.append(f'Dialogue: 0,{stamp(cursor)},{stamp(min(duration,cursor+span))},Default,,0,0,0,,{safe}')
        cursor+=span
    open(output_path,'w',encoding='utf-8').write(header+'\n'.join(events)+'\n')
