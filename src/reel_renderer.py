"""Multi-scene vertical reel renderer inspired by the Data AI News reference style.

Creates six distinct motion-graphic scenes. Presenter footage can be added as a
future scene source; this renderer never fabricates a real presenter.
"""
from PIL import Image, ImageDraw, ImageFont
import subprocess, textwrap, os, re, math

W, H = 1080, 1920
BG = "#071426"
PANEL = "#10243B"
CYAN = "#39D5FF"
PURPLE = "#9274FF"
WHITE = "#F7FAFF"
MUTED = "#AFC2D8"

def font(size, bold=False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    ]
    for path in paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def wrap(draw, text, fnt, max_width):
    words = str(text).split()
    lines, current = [], ""
    for word in words:
        candidate = (current + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=fnt)[2] <= max_width:
            current = candidate
        else:
            if current: lines.append(current)
            current = word
    if current: lines.append(current)
    return lines or [""]

def sentence_groups(script, count=5):
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", script) if s.strip()]
    if not sentences:
        sentences = [script.strip()]
    groups = [[] for _ in range(count)]
    # Balance by word count while preserving story order.
    total = sum(max(1, len(s.split())) for s in sentences)
    target = max(1, total / count)
    idx, used = 0, 0
    for sentence in sentences:
        if idx < count - 1 and used >= target and len(groups[idx]) > 0:
            idx += 1
            used = 0
        groups[idx].append(sentence)
        used += max(1, len(sentence.split()))
    return [" ".join(g) for g in groups]

def draw_base(index, label):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.ellipse((720, -240, 1320, 360), fill="#142B4B")
    d.ellipse((-360, 1500, 320, 2180), fill="#142B4B")
    d.rounded_rectangle((54, 70, 1026, 1848), radius=48, fill=PANEL, outline="#234866", width=3)
    d.text((100, 118), "DATA AI NEWS", font=font(34, True), fill=CYAN)
    d.text((100, 180), label.upper(), font=font(25, True), fill=PURPLE)
    d.rounded_rectangle((100, 1740, 980, 1750), radius=5, fill="#29445E")
    d.rounded_rectangle((100, 1740, 100 + int(880 * (index + 1) / 6), 1750), radius=5, fill=CYAN)
    d.text((100, 1785), "LEARN. DISCOVER. BUILD.", font=font(24, True), fill=MUTED)
    return im, d

def draw_chip(d, xy, text, fill=CYAN, color=BG):
    x, y = xy
    f = font(24, True)
    box = d.textbbox((0, 0), text, font=f)
    w = box[2] - box[0] + 44
    d.rounded_rectangle((x, y, x+w, y+58), radius=18, fill=fill)
    d.text((x+22, y+13), text, font=f, fill=color)

def draw_title(d, title, y=340, size=72, color=WHITE):
    f = font(size, True)
    lines = wrap(d, title, f, 850)
    for line in lines[:4]:
        d.text((100, y), line, font=f, fill=color, stroke_width=1, stroke_fill=BG)
        y += size + 22
    return y

def draw_body(d, text, y, size=38, max_lines=7):
    f = font(size)
    for line in wrap(d, text, f, 850)[:max_lines]:
        d.text((104, y), line, font=f, fill=WHITE)
        y += size + 22
    return y

def draw_visual(d, kind, y):
    # Topic-neutral but varied technical visual motifs.
    if kind == "network":
        nodes = [(260,y+100),(540,y+35),(820,y+100),(390,y+260),(700,y+260)]
        edges = [(0,1),(1,2),(0,3),(1,3),(1,4),(2,4),(3,4)]
        for a,b in edges:
            d.line((*nodes[a],*nodes[b]), fill=CYAN, width=7)
        for i,(x,yy) in enumerate(nodes):
            d.ellipse((x-42,yy-42,x+42,yy+42), fill=PURPLE if i==1 else "#1C4664", outline=CYAN, width=5)
    elif kind == "pipeline":
        labels = ["INPUT","MODEL","OUTPUT"]
        xs = [150, 430, 710]
        for i,x in enumerate(xs):
            d.rounded_rectangle((x,y+80,x+210,y+230), radius=24, fill="#173C5B", outline=CYAN, width=4)
            d.text((x+25,y+137), labels[i], font=font(28,True), fill=WHITE)
            if i < 2:
                d.line((x+220,y+155,x+265,y+155), fill=PURPLE, width=8)
                d.polygon([(x+265,y+155),(x+245,y+140),(x+245,y+170)], fill=PURPLE)
    elif kind == "metric":
        for i,h in enumerate([100,190,280,390]):
            x=190+i*180
            d.rounded_rectangle((x,y+430-h,x+105,y+430),radius=15,fill=CYAN if i==3 else "#315A7B")
        d.line((150,y+430,930,y+430),fill=MUTED,width=4)
    elif kind == "terminal":
        d.rounded_rectangle((130,y+60,950,y+380),radius=24,fill="#050D18",outline=CYAN,width=4)
        for i,line in enumerate(["> ingest data","> run model","> evaluate output","> deploy workflow"]):
            d.text((180,y+105+i*68),line,font=font(32,True),fill=CYAN if i==3 else WHITE)
    else:
        d.ellipse((360,y+50,720,y+410),outline=CYAN,width=12)
        d.line((540,y+95,540,y+235),fill=WHITE,width=12)
        d.line((540,y+235,650,y+300),fill=PURPLE,width=12)

def make_scenes(story, script, outdir, variant=0, storyboard=None):
    os.makedirs(outdir, exist_ok=True)
    title = story.get("title", "The latest technology update")
    groups = sentence_groups(script, 5)
    planned = (storyboard or {}).get("scenes", [])
    labels = [s.get("headline", "") for s in planned] if len(planned) == 6 else ["THE HOOK", "WHAT CHANGED", "HOW IT WORKS", "WHY IT MATTERS", "THE TAKEAWAY", "FOLLOW FOR MORE"]
    scenes = []
    for i in range(6):
        im, d = draw_base(i, labels[i])
        if i == 0:
            draw_chip(d, (100, 275), "THE BIG UPDATE")
            y = draw_title(d, (storyboard or {}).get("selected_hook", title), 390, 76, CYAN)
            draw_body(d, "Here's what you need to know — and why it matters.", y+45, 38, 3)
            draw_visual(d, ["network","pipeline","terminal"][variant % 3], 1120)
        elif i in (1,2,3,4):
            draw_title(d, labels[i] or ["WHAT HAPPENED?","UNDER THE HOOD","THE BIG IMPACT","WHAT TO REMEMBER"][i-1], 330, 64)
            draw_body(d, ("  •  ".join(planned[i].get("overlay_text", [])[:2]) or planned[i].get("visual_description", groups[i-1])) if planned else groups[i-1], 520, 39, 6)
            draw_visual(d, ["pipeline","terminal","metric","clock"][(i-1+variant) % 4], 1030)
            draw_chip(d, (100, 1480), ["THE DEVELOPMENT","THE TECHNOLOGY","THE OPPORTUNITY","THE TAKEAWAY"][i-1], PURPLE, WHITE)
        else:
            draw_chip(d, (100, 330), "DATA  •  AI  •  CLOUD")
            draw_title(d, (storyboard or {}).get("cta", "Want more practical tech updates?"), 470, 70, CYAN)
            draw_body(d, "Follow Data AI News. Share this with someone building with AI.", 800, 44, 5)
            draw_visual(d, ["network","metric","pipeline"][variant % 3], 1110)
        path = os.path.join(outdir, f"scene_{i+1:02d}.png")
        im.save(path, optimize=True)
        scenes.append(path)
    return scenes

def render(story, script, outdir, voice_path=None, storyboard=None):
    variant = int(os.getenv("RENDER_VARIANT", "0"))
    scenes = make_scenes(story, script, outdir, variant, storyboard)
    ass = os.path.join(outdir, "captions.ass")
    if voice_path and os.path.exists(voice_path):
        probe = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",voice_path],capture_output=True,text=True,check=True)
        duration = max(30.0, min(45.0, float(probe.stdout.strip()) + 2.0))
    else:
        raise RuntimeError("Narration is required; refusing to render a silent reel.")
    from src.caption_generator import make_ass
    make_ass(script, duration, ass)
    per_scene = duration / len(scenes)
    cmd = ["ffmpeg","-y"]
    for path in scenes:
        cmd += ["-loop","1","-t",f"{per_scene:.3f}","-i",path]
    cmd += ["-i",voice_path]
    filters=[]
    labels=[]
    for i in range(len(scenes)):
        frames = max(1, int(per_scene*30))
        filters.append(f"[{i}:v]scale=1200:2133,zoompan=z='min(zoom+0.0007,1.05)':d={frames}:s=1080x1920:fps=30,setsar=1,setpts=PTS-STARTPTS[v{i}]")
        labels.append(f"[v{i}]")
    filters.append("".join(labels)+f"concat=n={len(scenes)}:v=1:a=0,subtitles={ass}:force_style='FontName=DejaVu Sans,FontSize=34,Outline=2,Shadow=1',format=yuv420p[vout]")
    cmd += ["-filter_complex",";".join(filters),"-map","[vout]","-map",f"{len(scenes)}:a:0","-t",f"{duration:.3f}","-r","30","-c:v","libx264","-preset","veryfast","-crf","21","-c:a","aac","-b:a","160k","-shortest",os.path.join(outdir,"reel.mp4")]
    subprocess.run(cmd,check=True)
    return os.path.join(outdir,"reel.mp4")
