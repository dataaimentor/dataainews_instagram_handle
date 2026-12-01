from PIL import Image, ImageDraw, ImageFont
import subprocess, textwrap, os, math
from src.caption_generator import make_ass
W,H=1080,1920

def font(size,bold=False):
    p='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    return ImageFont.truetype(p,size) if os.path.exists(p) else ImageFont.load_default()

def make_scene(story, script, outdir):
    os.makedirs(outdir,exist_ok=True)
    img=Image.new('RGB',(W,H),'#071426'); d=ImageDraw.Draw(img)
    d.ellipse((690,-180,1300,430),fill='#182D52'); d.ellipse((-300,1450,400,2150),fill='#182D52')
    d.rounded_rectangle((55,70,1025,1850),radius=52,fill='#10243B',outline='#39D5FF',width=4)
    d.text((105,145),'DATA AI NEWS',font=font(38,True),fill='#39D5FF')
    d.text((105,290),'THE DAILY BRIEF',font=font(46,True),fill='#9274FF')
    y=430
    for line in textwrap.wrap(story['title'],25):
        d.text((105,y),line,font=font(66,True),fill='#F7FAFF'); y+=88
    d.rounded_rectangle((105,y+55,975,y+145),radius=24,fill='#39D5FF')
    d.text((140,y+73),'WHAT HAPPENED  •  WHY IT MATTERS',font=font(25,True),fill='#071426')
    y+=250
    excerpt=' '.join(script.split())
    for line in textwrap.wrap(excerpt[:460],34):
        d.text((105,y),line,font=font(35),fill='#F7FAFF'); y+=55
        if y>1570: break
    d.text((105,1730),'LEARN. DISCOVER. BUILD.',font=font(34,True),fill='#39D5FF')
    path=os.path.join(outdir,'visual.png'); img.save(path)
    return path

def render(story,script,outdir,voice_path=None):
    still=make_scene(story,script,outdir)
    ass=os.path.join(outdir,'captions.ass')
    if voice_path:
        probe=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',voice_path],capture_output=True,text=True,check=True)
        duration=max(8,float(probe.stdout.strip()))
    else: duration=18.0
    make_ass(script,duration,ass)
    mp4=os.path.join(outdir,'reel.mp4')
    # Subtle zoom creates motion; phrase captions are burned in and narration is attached when available.
    vf=f"scale=1200:2133,zoompan=z='min(zoom+0.00035,1.08)':d={int(duration*30)}:s=1080x1920:fps=30,subtitles={ass}:force_style='FontName=DejaVu Sans,FontSize=34,Outline=2,Shadow=1' ,format=yuv420p"
    cmd=['ffmpeg','-y','-loop','1','-i',still]
    if voice_path: cmd+=['-i',voice_path]
    cmd+=['-t',str(duration),'-vf',vf,'-r','30','-c:v','libx264','-preset','veryfast','-crf','22']
    if voice_path: cmd+=['-c:a','aac','-b:a','160k','-shortest']
    else: cmd+=['-an']
    cmd+=['-pix_fmt','yuv420p',mp4]
    subprocess.run(cmd,check=True)
    return mp4
