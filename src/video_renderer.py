import json, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
W,H=1080,1920
PALETTES=[['#FF6B6B','#FFD166','#06D6A0'],['#7B61FF','#FF8C42','#4CC9F0'],['#F72585','#B8F2E6','#F9C74F'],['#00B4D8','#90BE6D','#F9844A']]
REG='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; BOLD='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def ft(n,b=False): return ImageFont.truetype(BOLD if b else REG,n)
def wrap(draw,text,f,w):
 out=[]; line=''
 for word in str(text).split():
  test=(line+' '+word).strip()
  if draw.textbbox((0,0),test,font=f)[2]<=w: line=test
  else:
   if line: out.append(line)
   line=word
 if line: out.append(line)
 return out
def textblock(d,text,xy,width,size,color,bold=False,limit=3):
 x,y=xy; f=ft(size,bold)
 for line in wrap(d,text,f,width)[:limit]: d.text((x,y),line,font=f,fill=color); y+=size+12
 return y
def build_video(edition_path,outdir):
 data=json.loads(Path(edition_path).read_text()); stories=data['stories']; outdir=Path(outdir); outdir.mkdir(parents=True,exist_ok=True)
 pal=PALETTES[int(data['date'].replace('-',''))%len(PALETTES)]; frames=[]
 for i,s in enumerate(stories):
  im=Image.new('RGB',(W,H),'#081329'); d=ImageDraw.Draw(im); a=pal[i%3]
  d.ellipse((720,-250,1300,330),fill=a); d.rounded_rectangle((48,58,1032,1860),radius=48,fill='#10213B',outline='#36506F',width=4)
  d.text((92,100),'DATA AI NEWS',font=ft(34,True),fill='white'); d.text((92,155),f"{data['date']}  •  STORY {i+1}/8",font=ft(22,True),fill=a)
  d.rounded_rectangle((92,240,360,300),radius=18,fill=a); d.text((112,254),s['category'][:20].upper(),font=ft(21,True),fill='#081329')
  y=textblock(d,s['headline'],(92,360),870,74,'#FFFFFF',True,3)+24
  y=textblock(d,s['summary'],(100,y),850,34,'#BCCADA',False,4)+35
  bullets=s.get('bullets',[])[:3]; y=max(y,850)
  for j,b in enumerate(bullets):
   yy=y+j*175; d.rounded_rectangle((105,yy,975,yy+135),radius=25,fill=pal[j%3],outline='white',width=3)
   textblock(d,b,(140,yy+28),800,29,'#081329',True,2)
  d.rounded_rectangle((92,1530,988,1710),radius=25,fill='#243852',outline=a,width=3); d.text((125,1560),'WHY IT MATTERS',font=ft(23,True),fill=a)
  textblock(d,s['why_it_matters'],(125,1602),820,27,'white',False,2)
  d.rounded_rectangle((92,1770,988,1782),radius=6,fill='#384B65'); d.rounded_rectangle((92,1770,92+896*(i+1)//8,1782),radius=6,fill=a)
  d.text((92,1800),s['source_name'][:55],font=ft(20),fill='#BCCADA'); d.text((825,1800),'@dataainews',font=ft(20,True),fill=a)
  p=outdir/f'frame-{i+1:02d}.jpg'; im.save(p,quality=92); frames.append(p)
 concat=outdir/'frames.txt'; concat.write_text(''.join(f"file '{p.name}'\nduration 4.2\n" for p in frames)+f"file '{frames[-1].name}'\n")
 video=outdir/'data-ai-news.mp4'
 subprocess.run(['ffmpeg','-y','-f','concat','-safe','0','-i',concat.name,'-vf',f'scale={W}:{H},fps=30,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','22','-movflags','+faststart',video.name],cwd=outdir,check=True,capture_output=True)
 return video
