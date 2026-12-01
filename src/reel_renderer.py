from PIL import Image, ImageDraw, ImageFont
import subprocess, textwrap, os
W,H=1080,1920

def font(size,bold=False):
    candidates=['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
    for p in candidates:
        if os.path.exists(p): return ImageFont.truetype(p,size)
    return ImageFont.load_default()

def render(story,script,outdir):
    os.makedirs(outdir,exist_ok=True)
    img=Image.new('RGB',(W,H),'#071426'); d=ImageDraw.Draw(img)
    d.rounded_rectangle((60,80,1020,1840),radius=48,fill='#10243B',outline='#39D5FF',width=5)
    d.text((110,150),'DATA AI NEWS  /  DAILY BRIEF',font=font(34,True),fill='#39D5FF')
    d.text((110,310),'THE LATEST',font=font(48,True),fill='#9274FF')
    y=420
    for line in textwrap.wrap(story['title'],26):
        d.text((110,y),line,font=font(62,True),fill='#F7FAFF'); y+=82
    y=max(y+100,900)
    d.text((110,y),'WHY IT MATTERS',font=font(38,True),fill='#39D5FF'); y+=85
    for line in textwrap.wrap(' '.join(script.split())[:330],34):
        d.text((110,y),line,font=font(34),fill='#F7FAFF'); y+=52
        if y>1570: break
    d.text((110,1730),'Learn. Discover. Build.  •  Source in caption',font=font(28,True),fill='#39D5FF')
    still=os.path.join(outdir,'thumbnail.png'); img.save(still)
    # A simple motion-ready MP4 base; voice narration can be added in a later stage.
    mp4=os.path.join(outdir,'reel.mp4')
    subprocess.run(['ffmpeg','-y','-loop','1','-i',still,'-t','12','-r','30','-vf','format=yuv420p','-c:v','libx264','-pix_fmt','yuv420p',mp4],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return mp4
