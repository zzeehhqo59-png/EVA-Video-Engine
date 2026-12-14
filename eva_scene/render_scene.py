"""Original code-only animated 180-second proof of concept, no image assets."""
import argparse, json, math, subprocess, sys, tempfile, bisect, time, os
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"eva_video"))
from voice_registry import synthesize, validate_manifest
from arm_rig import CANVAS, ORIGIN, draw_arm, back_arm
from walk_rig import travel, draw_leg, REST, footfalls
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"eva_core"))
from text_guard import subtitle, select_font
from prop_motion import View, draw_cast, duel_story, showcase_story
from acting import EMOTIONS,GESTURES,draw_face,validate as validate_acting,performance,blink
from camera import Camera,Director,apply_camera
from environment import LOCATIONS,EnvironmentTimeline,paint_back,paint_weather,paint_front,render_location
from lighting import KINDS,Effects,Pulse,ground_shadow,shade_cast,draw_effects,camera_reaction
from production import plan_segments,render_segmented,make_key
from character_builder import PROFILES,profile,draw_base,accessories

W,H,FPS,SR=1280,720,24,24000
DURATION=180
UNIT=SR//FPS
FONT="/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf"
BOLD="/usr/share/fonts/truetype/noto/NotoSansThai-Bold.ttf"
NAMES={**{k:v.name for k,v in PROFILES.items()},"narrator":"ผู้บรรยาย"}
def run(*args): subprocess.run(list(map(str,args)),check=True)
def savej(path,obj): path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf8")
@lru_cache(maxsize=32)
def font(size,bold=False,content=""):
    latin="/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf"
    thai=BOLD if bold else FONT
    path=select_font(content,(latin,thai) if content.isascii() else (thai,latin))
    return ImageFont.truetype(path,size,layout_engine=ImageFont.Layout.RAQM)
def text(d,xy,s,size,fill,anchor="mm",bold=False):
    d.text(xy,s,fill=fill,font=font(size,bold,s),anchor=anchor)
def validate_text_assets(doc):
    strings=[("ประลองครั้งแรก",True),("EVA / ANIMATION TEST",False),("จบฉากทดลอง",False)]
    strings.extend((subtitle(NAMES[line["character"]],line["display_text"]),False)
                   for scene in doc["scenes"] for line in scene["dialogue"])
    # Validate all character labels before rendering any preview frames.
    for p in PROFILES.values():
        strings.extend([(p.name,True),(p.name,False),(p.costume.upper(),False),
                        (p.costume.upper()+" / "+p.hair_style.upper(),False)])
    for value,bold in strings:font(32,bold,value)
    print(f"Glyph preflight passed: {len(strings)} strings",flush=True)
def ease(x):
    x=max(0,min(1,x));return x*x*(3-2*x)
def decode(p):
    a=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(p),"-ac","1","-ar",str(SR),"-f","f32le","-"]),dtype="<f4").copy()
    if not 6000<=len(a)<=20*SR or not np.isfinite(a).all() or np.max(np.abs(a))<.005: raise ValueError("Invalid speech "+str(p))
    return a
def allocate(clips,weights,action_lines=None):
    # No duration padding: actual speech + natural pauses + action beats.
    action_lines=set(action_lines or [])
    frames=[math.ceil(len(a)/UNIT) for a in clips]
    pos=36;windows=[];ends=[]
    for i,(n,w) in enumerate(zip(frames,weights)):
        windows.append(pos*UNIT)
        pause=48 if i==len(frames)-1 else (27 if i in action_lines else 12)
        pos+=n+pause;ends.append(pos)
    if pos>DURATION*FPS: raise ValueError("Dialogue exceeds 180-second safety budget")
    return windows,ends
def add(dst,at,a):
    m=min(len(dst)-at,len(a))
    if m>0: dst[at:at+m]+=a[:m]

def poly(d,pts,fill,outline=None,width=1):
    d.polygon(pts,fill=fill)
    if outline:d.line(pts+[pts[0]],fill=outline,width=width,joint="curve")
def background():
    a=np.zeros((H,W,3),dtype=np.uint8)
    top=np.array([39,76,103]);bottom=np.array([232,209,164])
    for y in range(H):
        u=y/H;a[y,:,:]=top*(1-u)+bottom*u
    im=Image.fromarray(a);d=ImageDraw.Draw(im)
    d.ellipse((955,63,1075,183),fill="#f9ddb0")
    # Layered mountain silhouettes and atmospheric perspective.
    for j,(base,amp,col) in enumerate([(330,130,"#9aadb0"),(390,150,"#718f98"),(450,125,"#507780"),(505,100,"#385e64")]):
        pts=[(-50,H),(-50,base)]+[(x,base-amp*(.38+.32*math.sin(x/111+j*1.7)+.24*math.sin(x/53+j))) for x in range(-50,W+51,20)]+[(W+50,H)]
        d.polygon(pts,fill=col)
    # Distant pagoda, courtyard walls and painted roof.
    d.rectangle((510,240,770,470),fill="#d6c09d",outline="#4b5350",width=4)
    for y,width in [(240,390),(305,345)]:
        x=640;poly(d,[(x-width//2,y+32),(x-110,y-18),(x-70,y-33),(x+70,y-33),(x+110,y-18),(x+width//2,y+32),(x,y+13)],"#344a50","#26363c",3)
        for i in range(-100,101,25):d.line((x+i,y-15,x+i*1.4,y+20),fill="#70807a",width=2)
    d.rectangle((595,347,685,469),fill="#503a36");d.rectangle((607,358,673,469),fill="#2c3434")
    for x in [530,750]:d.rectangle((x-8,331,x+8,471),fill="#914f46")
    d.rectangle((0,460,W,720),fill="#9ca49b")
    for x in range(-400,1800,125):d.line((640+(x-640)*.23,460,x,720),fill="#788b87",width=2)
    for y in [476,500,535,580,635,705]:d.line((0,y,W,y),fill="#788b87",width=2)
    d.ellipse((310,478,970,645),outline="#e7cf91",width=5)
    d.ellipse((328,486,952,637),outline="#d0bd8b",width=2)
    for x in [90,1185]:
        d.rectangle((x-6,250,x+6,480),fill="#534b43")
        d.line((x-36,270,x+36,270),fill="#534b43",width=5)
        for dx in [-27,27]:
            d.rounded_rectangle((x+dx-15,274,x+dx+15,318),radius=10,fill="#ad5548",outline="#e3b276",width=2)
            d.line((x+dx,318,x+dx,333),fill="#e3b276",width=2)
    return im

@lru_cache(maxsize=512)
def sprite(role,face,pose,mouth,blink,step,tick=0,speaking=False,gait=REST,managed_props=False,left_target=None,right_target=None,expression=None,gaze=0,eyelid=1.,mouth_level=0):
    im=Image.new("RGBA",(250,300));d=ImageDraw.Draw(im)
    p=profile(role)
    ink="#303744";skin=p.skin;robe=p.primary;light=p.secondary
    draw_base(d,p)
    if expression is None:
        expression=EMOTIONS["determined" if pose=="attack" else "neutral"]
        eyelid=0. if blink else 1.
        mouth_level=2 if mouth else 0
    draw_face(d,role,expression,gaze,eyelid,mouth_level,ink,iris=p.iris,skin=p.skin)
    accessories(d,p)
    canvas=Image.new("RGBA",CANVAS);d=ImageDraw.Draw(canvas)
    def arm(side):
        target=left_target if side==-1 else right_target
        draw_arm(d,side,pose,tick,speaking,robe,light,skin,ink,weapon=side==1 and not managed_props and role=="girl" and pose in ("ready","attack"),target=target,accent=p.accent,gait=gait)
    # Trailing walk arm is painted behind the torso for depth; others in front.
    behind=[s for s in (-1,1) if back_arm(s,pose,gait,left_target if s==-1 else right_target)]
    for side in behind:arm(side)
    canvas.paste(im,ORIGIN,im);d=ImageDraw.Draw(canvas)
    for side in (-1,1):
        if side not in behind:arm(side)
    legs=Image.new('RGBA',CANVAS);ld=ImageDraw.Draw(legs)
    for side in (-1,1):draw_leg(ld,gait,side,ink,p.trousers,p.boots)
    legs.alpha_composite(canvas,(0,gait[4]))
    im=legs
    if face<0:im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return im

# (beat, actor, anchor, delay seconds, from x, to x, seconds, face)
# anchor "beat": first line of the beat; "second_last": start of the penultimate line.
WALKS=(
    ("arrival","hero","beat",0.,260,440,3.6,1),
    ("duel","girl","beat",0.,830,650,3.,-1),
    ("duel","hero","beat",.65,440,368,1.8,1),
    ("surprise","hero","beat",0.,368,440,1.8,1),
    ("magic","girl","beat",0.,650,830,3.6,-1),
    ("ending","hero","second_last",0.,440,260,3.6,-1),
)
def walk_start(spec,lines,starts):
    """Absolute (fractional) frame where a WALKS entry begins."""
    beat,actor,anchor,delay=spec[:4]
    if anchor=="second_last":base=starts[-2]
    else:base=starts[next(i for i,l in enumerate(lines) if l["beat"]==beat)]
    return base+delay*FPS

MOTION_ASSETS=("step","whoosh","impact","magic")
def action_events(lines,starts,effects,story_frames):
    """SFX cues derived from on-screen actions instead of fixed line offsets.

    step   -> every actual footfall of every walk (same gait the renderer draws)
    whoosh -> the chop moment of each authored sword strike (slash/wind VFX cue)
    impact -> the stumble dust burst
    magic  -> start of the golden aura
    """
    out=[]
    for spec in WALKS:
        s0=walk_start(spec,lines,starts)
        for ff in footfalls(spec[4],spec[5],spec[6],FPS):
            frame=int(round(s0+ff))
            if 0<=frame<story_frames:
                x=travel(spec[4],spec[5],ff/FPS,spec[6],spec[7])[0]
                out.append({"asset":"step","frame":frame,"actor":spec[1],"source":"footfall","pan":round(max(-.6,min(.6,(x-640)/640*.8)),3)})
    for e in effects.events if effects is not None else ():
        if e.kind in STRIKE_KINDS:asset,frame="whoosh",e.start+round(.38*(e.end-e.start))
        elif e.kind=="dust":asset,frame="impact",e.start
        elif e.kind=="aura":asset,frame="magic",e.start
        else:continue
        if 0<=frame<story_frames:out.append({"asset":asset,"frame":frame,"actor":e.actor,"source":"vfx:"+e.id})
    return sorted(out,key=lambda e:e["frame"])

STRIKE_KINDS=("slash","wind")
def strike_progress(effects,f,actor="girl"):
    """0..1 progress of the actor's authored sword strike at frame f, else None."""
    if effects is None:return None
    for e in effects.events:
        if e.actor==actor and e.kind in STRIKE_KINDS and e.start<=f<e.end:
            return (f-e.start)/max(1,e.end-e.start-1)
    return None

def draw_frame(base,t,lines,starts,ends,events,voice,story=None,acting_cues=None,director=None,environments=None,effects=None):
    f=int(round(t*FPS));i=max(0,min(len(lines)-1,bisect.bisect_right(starts,f)-1))
    line=lines[i];beat=line["beat"]; start=starts[i]; end=ends[i]
    u=max(0,(f-start)/FPS);talk=start<=f<line["end_frame"]
    im=base.copy();d=ImageDraw.Draw(im)
    # animated mist bands and drifting leaves, all drawn with code.
    for k in range(5):
        x=((t*(9+k*2)+k*283)%(W+380))-190
        y=205+k*37
        d.arc((x,y,x+260,y+28),190,355,fill="#b7c2b8",width=2)
    for k in range(13):
        x=(k*139+t*(14+k%4*8))%W;y=235+(k*53+t*5)%230
        d.ellipse((x,y,x+5,y+2),fill="#e1c58d")
    phase=(f-start)/max(1,end-start)
    hx,gx=440.,830.;hy=gy=527;hp=gp="idle";hf,gf=1,-1
    hg=gg=REST;ht=gt=0;hw=gw=False
    # Blocking comes from the shared WALKS table so footstep SFX use the same gait.
    for spec in WALKS:
        if spec[0]!=beat or (spec[2]=="second_last" and i<len(lines)-2):continue
        x,g,tk,w=travel(spec[4],spec[5],(f-walk_start(spec,lines,starts))/FPS,spec[6],spec[7])
        if spec[1]=="hero":hx,hg,ht,hw,hf=x,g,tk,w,spec[7]
        else:gx,gg,gt,gw,gf=x,g,tk,w,spec[7]
    if beat in ("challenge","duel"):gp="ready"
    elif beat=="surprise":gx=650;gp="ready"
    if story is None:story=duel_story(starts,lines)
    snapshot=story.snapshot(f)
    strike=strike_progress(effects,f)
    views=[]
    for x,y,role,face,p,gait,gait_tick,walking in [(hx,hy,"hero",hf,hp,hg,ht,hw),(gx,gy,"girl",gf,gp,gg,gt,gw)]:
        perf=performance(acting_cues or {},role,lines,starts,ends,i,f,voice,SR,FPS)
        pose=p if p!="idle" else ("walk" if walking else "idle")
        tick=gait_tick if walking else int(t*(24 if p=="attack" else 10))%24
        occupied=any(item["location"]["kind"]=="actor" and item["location"]["ref"]==role and item["location"]["slot"] in ("left_hand","right_hand") for item in snapshot["props"].values())
        interacting=snapshot["transition"] and snapshot["transition"]["actor"]==role
        if pose=="idle" and not occupied and not interacting and perf.gesture!="none":
            pose="gesture:"+perf.gesture;tick=perf.tick
        # One authored strike per action event (slash/wind VFX cue), never a loop.
        if role=="girl" and strike is not None and occupied and not interacting:
            pose="attack";tick=round(strike*23)
        views.append(View(role,role,x,y,face,pose,tick,bool(perf.mouth),False,talk and line["character"]==role,gait,
                          expression=perf.expression,gaze=perf.gaze,eyelid=perf.eyelid,mouth_level=perf.mouth))
    anchors={v.actor:(v.x,v.y,snapshot["actors"][v.actor]["altitude"]) for v in views}
    cam=director.camera(f,anchors) if director is not None else Camera(W/2,H/2,1.)
    env=environments.at(beat) if environments is not None else None
    pulses=effects.at(f,anchors) if effects is not None else []
    if effects is not None and director is not None:cam=camera_reaction(cam,pulses,W,H)
    if env is not None:
        im=paint_back(env,cam)
        paint_weather(im,env,t)
    if effects is not None:
        draw_effects(im,pulses)
        for x,y,alt in anchors.values():ground_shadow(im,x,y,alt,env,pulses)
        cast=Image.new("RGBA",(W,H))
        draw_cast(cast,snapshot,views,sprite,shadows=False)
        cast=shade_cast(cast,env,pulses)
        im.paste(cast,(0,0),cast)
        draw_effects(im,pulses,front=True)
    else:draw_cast(im,snapshot,views,sprite)
    d=ImageDraw.Draw(im)
    # Legacy effects only when no authored VFX timeline is supplied.
    if effects is None and beat in ("duel","magic","surprise"):
        cx,cy=(hx,hy-115) if beat!="duel" else (gx-90,gy-120)
        for k in range(3):
            r=40+((t*65+k*55)%155)
            if beat=="duel":
                if k==0 and .25<phase<.7:d.arc((cx-r,cy-r,cx+r,cy+r),205,340,fill="#e7f2db",width=2)
            elif beat=="magic":d.ellipse((cx-r,cy-r,cx+r,cy+r),outline="#eac76c",width=2)
        for k in range(12):
            a=k*math.tau/12+t*.7;r=65+45*math.sin(t*2+k)
            px=cx+math.cos(a)*r;py=cy+math.sin(a)*r
            d.ellipse((px-2,py-2,px+2,py+2),fill="#f9e1a6")
    # Camera affects only the world, never screen-space text and letterboxing.
    if env is not None:paint_front(im,env,t)
    if director is not None:im=apply_camera(im,cam)
    d=ImageDraw.Draw(im)
    # restrained cinematic framing; dialogue only while relevant.
    d.rectangle((0,0,W,35),fill="#17272e");d.rectangle((0,655,W,H),fill="#17272e")
    if f<36:
        text(d,(640,95),"ประลองครั้งแรก",46,"#f8e7b9",bold=True)
        text(d,(640,150),"EVA / ANIMATION TEST",20,"#e8d6a8")
    if talk:
        s=subtitle(NAMES[line["character"]],line["display_text"]);size=32
        while d.textlength(s,font=font(size,False,s))>1160 and size>18:size-=1
        if d.textlength(s,font=font(size,False,s))>1160:
            raise ValueError("Subtitle too wide; split dialogue before rendering: "+s)
        text(d,(640,687),s,size,"#f8eed8")
    elif beat=="ending" and f>=ends[-1]-30:
        text(d,(640,685),"จบฉากทดลอง",26,"#f8eed8")
    return im

def save_walk_preview(diag):
    """Small real rendered GIF; independent from TTS and remote sound downloads."""
    frames=[];base=background()
    for i in range(96):
        t=i/24
        x,g,tick,moving=travel(300,700,t,4.,1)
        im=base.copy();d=ImageDraw.Draw(im)
        d.ellipse((x-58,519,x+58,542),fill="#63716d")
        sp=sprite("hero",1,"walk" if moving else "idle",False,False,False,tick,False,g)
        im.paste(sp,(round(x-CANVAS[0]/2),527-284-ORIGIN[1]),sp)
        frames.append(im.resize((640,360),Image.Resampling.LANCZOS))
    frames[0].save(diag/"walk-preview.gif",save_all=True,append_images=frames[1:],duration=42,loop=0,disposal=2)

def save_prop_preview(out):
    """Real frames driven by Story snapshots, independent of the speech pipeline."""
    story=showcase_story();base=background();frames=[];samples=[]
    for f in range(0,649,4):
        snap=story.snapshot(f);im=base.copy()
        # Keep the preview close enough for grip/prop contact inspection.
        views=[View("hero","hero",535,527,1),View("girl","girl",725,527,-1)]
        draw_cast(im,snap,views,sprite)
        d=ImageDraw.Draw(im);d.rectangle((0,0,W,38),fill="#17272e")
        label=snap["transition"]["action"].upper().replace("_"," ") if snap["transition"] else "HOLD"
        text(d,(640,19),"EVA / CONTINUITY TEST  -  "+label,20,"#f8e7b9")
        frame=im.resize((640,360),Image.Resampling.LANCZOS);frames.append(frame)
        if f in (0,48,96,192,240,300,396,432,516,624):samples.append(frame)
    frames[0].save(out/"prop-continuity-preview.gif",save_all=True,append_images=frames[1:],duration=167,loop=0,disposal=2)
    sheet=Image.new("RGB",(1280,360*5))
    for i,frame in enumerate(samples):sheet.paste(frame,((i%2)*640,(i//2)*360))
    sheet.save(out/"prop-contact-sheet.png")
    savej(out/"prop-continuity.json",{"fps":24,"sample_stride":4,"frames":[story.snapshot(f) for f in range(649)]})
def save_acting_preview(out):
    sheet=Image.new("RGB",(960,690),"#e5d7b9")
    for i,(name,expr) in enumerate(EMOTIONS.items()):
        x=i%4*240;y=i//4*230
        sp=sprite("hero",1,"idle",False,False,False,managed_props=True,expression=expr,gaze=2)
        crop=sp.crop((174,45,347,230))
        sheet.paste(crop,(x+33,y+8),crop)
        text(ImageDraw.Draw(sheet),(x+120,y+210),name.upper(),18,"#253744")
    sheet.save(out/"expression-library.png")
    base=background().resize((640,360),Image.Resampling.LANCZOS);frames=[]
    for k,(g,e) in enumerate(zip(("explain","plead","shrug","salute","think","celebrate"),("curious","worried","confused","relieved","embarrassed","happy"))):
        for i in range(0,25,2):
            im=base.copy()
            for role,face,x,expr,pose,tick in [("hero",1,218,e,"gesture:"+g,i),("girl",-1,420,"curious","idle",0)]:
                sp=sprite(role,face,pose,False,False,False,tick,False,REST,True,
                          expression=EMOTIONS[expr],gaze=3,eyelid=blink(k*26+i,role),mouth_level=(i//2)%4 if role=="hero" and i<22 else 0)
                sp=sp.resize((260,190),Image.Resampling.LANCZOS);im.paste(sp,(x-130,100),sp)
            d=ImageDraw.Draw(im);d.rectangle((0,0,640,30),fill="#17272e");text(d,(320,15),g.upper()+" / "+e.upper(),16,"#f8e7b9")
            frames.append(im)
    frames[0].save(out/"acting-preview.gif",save_all=True,append_images=frames[1:],duration=83,loop=0,disposal=2)
def load_effects(doc,lines,starts):
    raw=json.loads(Path(__file__).with_name("vfx_cues.json").read_text(encoding="utf8"))
    return Effects(raw,lines,starts,doc["characters"],FPS)

def load_environments(doc):
    raw=json.loads(Path(__file__).with_name("environment_cues.json").read_text(encoding="utf8"))
    return EnvironmentTimeline(raw,[scene["id"] for scene in doc["scenes"]])

def load_director(lines,starts,actors):
    raw=json.loads(Path(__file__).with_name("camera_cues.json").read_text(encoding="utf8"))
    return Director(raw,lines,starts,actors,W,H,FPS)

def preview_timeline(doc):
    # Explicit synthetic timing for silent visual inspection, not final audio timing.
    lines=[dict(line,beat=scene["id"]) for scene in doc["scenes"] for line in scene["dialogue"]]
    starts=[36+i*48 for i in range(len(lines))]
    ends=[f+48 for f in starts]
    for line,f in zip(lines,starts):line["end_frame"]=f+36
    return lines,starts,ends

def save_camera_preview(out,doc):
    lines,starts,ends=preview_timeline(doc)
    director=load_director(lines,starts,doc["characters"])
    acting=validate_acting(json.loads(Path(__file__).with_name("acting_cues.json").read_text(encoding="utf8")),lines,doc["characters"])
    story=duel_story(starts,lines);base=background();voice=np.zeros(ends[-1]*UNIT,np.float32)
    environments=load_environments(doc)
    effects=load_effects(doc,lines,starts)
    # Sample the actual full-render path. Preview is 6 fps; original scene stays 24 fps.
    frames=[]
    for f in range(0,ends[-1],4):
        im=draw_frame(base,f/FPS,lines,starts,ends,[],voice,story,acting,director,environments,effects)
        frames.append(im.resize((640,360),Image.Resampling.LANCZOS))
    frames[0].save(out/"cinematic-preview.gif",save_all=True,append_images=frames[1:],duration=167,loop=0,disposal=2)
    chosen=[]
    for mode in ("wide","two","medium","close","follow","detail"):
        shot=next((s for s in director.shots if s.mode==mode),None)
        if shot is None:continue
        f=min(ends[-1]-1,shot.frame+max(8,shot.ease_frames))
        im=draw_frame(base,f/FPS,lines,starts,ends,[],voice,story,acting,director,environments,effects).resize((640,360))
        chosen.append((mode,im))
    sheet=Image.new("RGB",(1280,390*3),"#17272e")
    d=ImageDraw.Draw(sheet)
    for i,(label,im) in enumerate(chosen):
        x=i%2*640;y=i//2*390;sheet.paste(im,(x,y))
        text(d,(x+320,y+375),label.upper(),18,"#f8e7b9")
    sheet.save(out/"camera-shot-library.png")
    savej(out/"camera-preview-timeline.json",{"synthetic_timing":True,"fps":FPS,"shots":director.report()})

def draw_character_header(d,p):
    # Thai and Latin labels are separate font runs. Never bypass glyph checks.
    d.rectangle((0,0,640,35),fill="#17272e")
    text(d,(160,17),p.name,20,"#f8e7b9",bold=True)
    d.line((320,8,320,27),fill="#657a7c",width=1)
    text(d,(480,17),p.costume.upper(),16,"#f8e7b9")

def save_character_preview(out):
    # Same renderer and animation rig as the full scene, no neural audio.
    ids=list(PROFILES);cols=3;cell_w,cell_h=360,350
    sheet=Image.new("RGB",(cols*cell_w,math.ceil(len(ids)/cols)*cell_h),"#182c34")
    d=ImageDraw.Draw(sheet)
    for i,id in enumerate(ids):
        x=i%cols*cell_w;y=i//cols*cell_h;p=profile(id)
        d.rounded_rectangle((x+9,y+9,x+cell_w-9,y+cell_h-9),radius=13,fill="#e4d5b7")
        d.ellipse((x+116,y+252,x+244,y+278),fill="#b9b2a1")
        sp=sprite(id,1,"idle",False,False,False,managed_props=True,expression=EMOTIONS["neutral"])
        crop=sp.crop((75,0,445,335)).resize((296,268),Image.Resampling.LANCZOS)
        sheet.paste(crop,(x+32,y+8),crop)
        text(d,(x+180,y+298),p.name,25,"#263743",bold=True)
        text(d,(x+180,y+328),p.costume.upper()+" / "+p.hair_style.upper(),16,"#526269")
    sheet.save(out/"character-library.png")
    frames=[];base=background().resize((640,360),Image.Resampling.LANCZOS)
    for i,id in enumerate(ids):
        for f in range(0,24,2):
            im=base.copy();pose="gesture:explain" if i%2==0 else "gesture:celebrate"
            sp=sprite(id,1 if i%2==0 else -1,pose,False,False,False,f,False,REST,True,
                      expression=EMOTIONS["happy" if i%2==0 else "determined"],eyelid=blink(i*24+f,id))
            sp=sp.resize((416,304),Image.Resampling.LANCZOS);im.paste(sp,(112,28),sp)
            draw_character_header(ImageDraw.Draw(im),profile(id))
            frames.append(im)
    frames[0].save(out/"character-animation-preview.gif",save_all=True,append_images=frames[1:],duration=83,loop=0,disposal=2)

def save_environment_preview(out):
    ids=list(LOCATIONS);sheet=Image.new("RGB",(1280,390*math.ceil(len(ids)/2)),"#17272e")
    d=ImageDraw.Draw(sheet);frames=[]
    for i,id in enumerate(ids):
        env=LOCATIONS[id];x=i%2*640;y=i//2*390
        im=render_location(env,t=1.0).resize((640,360),Image.Resampling.LANCZOS)
        sheet.paste(im,(x,y))
        text(d,(x+320,y+375),id.upper().replace("_"," "),18,"#f8e7b9")
        for j in range(12):
            cam=Camera(480+320*j/11,360,1.5)
            frame=apply_camera(render_location(env,cam,j/6),cam).resize((640,360),Image.Resampling.LANCZOS)
            fd=ImageDraw.Draw(frame);fd.rectangle((0,0,640,28),fill="#17272e")
            text(fd,(320,14),id.upper().replace("_"," "),16,"#f8e7b9")
            frames.append(frame)
    sheet.save(out/"environment-library.png")
    frames[0].save(out/"environment-preview.gif",save_all=True,append_images=frames[1:],duration=167,loop=0,disposal=2)
    savej(out/"environment-info.json",{"locations":ids,"layers":["sky","far","mid","ground","foreground"],"weather_layers":2,"preview_only":True})

def save_lighting_preview(out):
    kinds=sorted(KINDS);sheet=Image.new("RGB",(1280,390*4),"#17272e")
    envs=("sect_day","city_night","village_dusk","room_night")
    frames=[];story=showcase_story();snap=story.snapshot(0)
    for i,kind in enumerate(kinds):
        env=LOCATIONS[envs[i%len(envs)]]
        views=[View("hero","hero",535,527,1),View("girl","girl",745,527,-1)]
        for j in range(1,13):
            u=j/13;pulse=Pulse(kind,535,519 if kind=="dust" else 415,u,.9,19,4 if kind=="burst" else 0)
            pulses=[pulse];cam=camera_reaction(Camera(640,360,1.2),pulses)
            im=paint_back(env,cam);paint_weather(im,env,u)
            draw_effects(im,pulses)
            for v in views:ground_shadow(im,v.x,v.y,0,env)
            cast=Image.new("RGBA",(W,H));draw_cast(cast,snap,views,sprite,shadows=False)
            cast=shade_cast(cast,env,pulses);im.paste(cast,(0,0),cast)
            draw_effects(im,pulses,front=True);paint_front(im,env,u)
            frame=apply_camera(im,cam).resize((640,360),Image.Resampling.LANCZOS)
            if j==5:
                x=i%2*640;y=i//2*390;sheet.paste(frame,(x,y))
                text(ImageDraw.Draw(sheet),(x+320,y+375),kind.upper(),18,"#f8e7b9")
            fd=ImageDraw.Draw(frame);fd.rectangle((0,0,640,28),fill="#17272e")
            text(fd,(320,14),kind.upper(),16,"#f8e7b9");frames.append(frame)
    sheet.save(out/"lighting-vfx-library.png")
    frames[0].save(out/"lighting-vfx-preview.gif",save_all=True,append_images=frames[1:],duration=100,loop=0,disposal=2)

CREDIT_PAGES=2
CREDIT_SECONDS=5
def credit_frame(frame):
    page=min(CREDIT_PAGES-1,max(0,frame//(CREDIT_SECONDS*FPS)))
    im=Image.new("RGB",(W,H),"#17272e");d=ImageDraw.Draw(im)
    d.line((220,170,1060,170),fill="#c7a36c",width=2)
    if page==0:
        text(d,(640,110),"ประลองครั้งแรก",46,"#f8e7b9",bold=True)
        text(d,(640,230),"EVA VIDEO ENGINE",30,"#f8e7b9",bold=True)
        text(d,(640,290),"ภาพและแอนิเมชันสร้างด้วยโค้ด",32,"#f8eed8")
        text(d,(640,350),"เสียงพากย์ภาษาไทย",30,"#f8eed8")
        text(d,(640,410),"Thai Som / NewVoice",25,"#b8c7c9")
        text(d,(640,565),"COMMERCIAL VOICE RIGHTS NOT CERTIFIED",19,"#b8c7c9")
    else:
        text(d,(640,110),"SOUND EFFECT CREDITS",32,"#f8e7b9",bold=True)
        text(d,(640,217),"Heroes of Hawks Haven sound package - Tuomo Untinen (Reemax)",24,"#f8eed8")
        text(d,(640,260),"CC BY 3.0  /  Audio trimmed, looped, level-adjusted and mixed",21,"#b8c7c9")
        text(d,(640,300),"https://creativecommons.org/licenses/by/3.0/",20,"#b8c7c9")
        text(d,(640,340),"https://opengameart.org/content/rpg-sound-package",20,"#b8c7c9")
        text(d,(640,410),"50 RPG sound effects - Kenney / CC0",24,"#f8eed8")
        text(d,(640,455),"https://opengameart.org/content/50-rpg-sound-effects",20,"#b8c7c9")
    return im

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",default="output-scene");ap.add_argument("--preview-only",action="store_true");ap.add_argument("--resume-dir",default=".eva-cache/render");args=ap.parse_args()
    clock=time.monotonic(); timings={}
    def mark(stage):
        timings[stage]=round(time.monotonic()-clock,2);print(json.dumps({"stage":stage,"elapsed_seconds":timings[stage]}),flush=True)
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True);diag=out/"diagnostics";diag.mkdir(exist_ok=True)
    doc=validate_manifest(json.loads(Path(__file__).with_name("scene.json").read_text(encoding="utf8")))
    if not features.check_feature("raqm"):raise RuntimeError("RAQM required")
    validate_text_assets(doc)
    pre_lines,pre_starts,_=preview_timeline(doc)
    load_director(pre_lines,pre_starts,doc["characters"])
    environments=load_environments(doc)
    load_effects(doc,pre_lines,pre_starts)
    for page in range(CREDIT_PAGES):credit_frame(page*CREDIT_SECONDS*FPS)
    mark("glyph-preflight")
    if args.preview_only:
        save_lighting_preview(out)
        save_environment_preview(out)
        save_character_preview(out)
        save_walk_preview(diag)
        save_prop_preview(out)
        save_acting_preview(out)
        save_camera_preview(out,doc)
        sheet=Image.new("RGB",(1040,760),"#e1d3b1")
        for i,(role,face,pose,tick) in enumerate([("hero",1,"idle",0),("girl",-1,"ready",0),("girl",1,"attack",6),("girl",-1,"attack",18)]):
            sp=sprite(role,face,pose,False,False,False,tick,False,REST)
            sheet.paste(sp,((i%2)*520,(i//2)*380),sp)
        sheet.save(out/"rig-preview.png")
        subtitle_sheet=Image.new("RGB",(1280,180),"#17272e");d=ImageDraw.Draw(subtitle_sheet)
        sample=doc["scenes"][0]["dialogue"][0]
        text(d,(640,90),subtitle(NAMES[sample["character"]],sample["display_text"]),32,"#f8eed8")
        subtitle_sheet.save(out/"subtitle-preview.png")
        mark("visual-preview")
        savej(out/"preview-info.json",{"status":"preview_only","no_audio":True,"timings":timings})
        return
    import soundfile as sf
    from recorded_sfx import prepare, mix
    from verify_audio import VoiceQA
    from speech_cache import SpeechCache,cache_key
    # Fail before loading TTS/Whisper if external audio assets are unavailable.
    mark("sfx-preflight-start")
    bank,ambient=prepare(diag/"source-sfx",SR)
    mark("sfx-preflight-complete")
    lines=[];cues=[]
    for scene in doc["scenes"]:
        for line in scene["dialogue"]:lines.append(dict(line,beat=scene["id"],voice=doc["characters"][line["character"]]))
        cues.extend(scene["sfx"])
    qa=VoiceQA(out,SR);clips=[];source_ok=True
    cache=SpeechCache(os.getenv("EVA_SPEECH_CACHE",".eva-cache/speech"))
    mark("source-speech-start")
    with tempfile.TemporaryDirectory() as td:
        for line in lines:
            key=cache_key(line["spoken_text"],line["voice"],SR)
            a=cache.load(key,SR);passed=False
            if a is not None:
                passed=qa.check(a,line["spoken_text"],f"source-{line['id']}-cache")
                if not passed:cache.invalidate(key)
            if not passed:
                for attempt in range(3):
                    p=Path(td)/f"{line['id']}-{attempt}.wav"
                    synthesize(line["spoken_text"],line["voice"],p)
                    a=decode(p)
                    sf.write(diag/f"{line['id']}-try{attempt+1}.wav",a,SR,subtype="PCM_16")
                    if qa.check(a,line["spoken_text"],f"source-{line['id']}-try{attempt+1}"):
                        passed=True;cache.save(key,a);break
            if not passed:
                qa.fail("Source speech failed: "+line["id"])
                raise RuntimeError("Source QA failed; stopping before render")
            clips.append(a)
    mark("source-speech-complete")
    qa.report["cache"]={"speech_hits":cache.hits,"speech_misses":cache.misses,"source_asr_rechecked":True};qa.save()
    action_ids={c["after_line"] for c in cues}
    samples,ends=allocate(clips,[x["weight"] for x in lines],{i for i,l in enumerate(lines) if l["id"] in action_ids});starts=[x//UNIT for x in samples]
    story_frames=ends[-1];total_frames=story_frames+CREDIT_PAGES*CREDIT_SECONDS*FPS
    if total_frames>DURATION*FPS:raise ValueError("Scene plus credits exceeds approved 180-second test budget")
    total=total_frames/FPS; n=total_frames*UNIT;voice=np.zeros(n,np.float32);windows=[]
    for line,a,pos in zip(lines,clips,samples):
        add(voice,pos,a);line["start_sample"]=pos;line["end_sample"]=pos+len(a);line["end_frame"]=math.ceil((pos+len(a))/UNIT)
        windows.append((pos/SR,(pos+len(a))/SR))
    byid={l["id"]:l for l in lines}
    story_frames_audio=ends[-1]
    vfx=load_effects(doc,lines,starts)
    # Narrative cues (bell, comedy) stay on their line; physical sounds follow the action.
    events=[dict(c,sample=byid[c["after_line"]]["end_sample"]+round(c["offset_seconds"]*SR)) for c in cues if c["asset"] not in MOTION_ASSETS]
    events+=[dict(e,sample=e["frame"]*UNIT) for e in action_events(lines,starts,vfx,story_frames_audio)]
    events.sort(key=lambda e:e["sample"])
    bed,fx,mixed=mix(voice,events,bank,ambient,SR)
    # Credits retain ambience; fade the actual master only at the final second.
    fade=np.linspace(1.,0.,SR,dtype=np.float32)
    bed[-SR:]*=fade;fx[-SR:]*=fade[:,None];mixed[-SR:]*=fade[:,None]
    mark("audio-mix-complete")
    gaps=[windows[i+1][0]-windows[i][1] for i in range(len(windows)-1)]
    pacing={"duration_seconds":total,"speech_window_seconds":sum(b-a for a,b in windows),"mean_interline_gap_seconds":float(np.mean(gaps)),"max_interline_gap_seconds":max(gaps),"passed":max(gaps)<=1.2}
    if not pacing["passed"]:raise RuntimeError("Excessive interline gap")
    print(json.dumps({"pacing":pacing},ensure_ascii=False),flush=True)
    for name,a in [("narration",voice),("ambience",bed),("effects",fx),("mixed",mixed)]:sf.write(diag/(name+".wav"),a,SR,subtype="PCM_16")
    savej(diag/"timeline.json",{"duration":total,"fps":FPS,"sample_rate":SR,"lines":lines,"events":events,"pacing":pacing})
    mark("render-start")
    story=duel_story(starts,lines)
    acting_cues=validate_acting(json.loads(Path(__file__).with_name("acting_cues.json").read_text(encoding="utf8")),lines,doc["characters"])
    director=load_director(lines,starts,doc["characters"])
    savej(diag/"camera-timeline.json",{"fps":FPS,"shots":director.report()})
    savej(diag/"environment-timeline.json",{"scenes":{k:v.id for k,v in environments.scenes.items()}})
    effects=load_effects(doc,lines,starts)
    savej(diag/"vfx-timeline.json",{"fps":FPS,"effects":effects.report()})
    base=background();target=out/"scene-paced.mp4"
    def frame_at(f):
        if f>=story_frames:return credit_frame(f-story_frames)
        return draw_frame(base,f/FPS,lines,starts,ends,events,voice,story,acting_cues,director,environments,effects)
    def state_at(f):
        return story.snapshot(min(f,story_frames))
    cuts=[starts[i] for i in range(1,len(lines)) if lines[i]["beat"]!=lines[i-1]["beat"]]+[story_frames]
    segments=plan_segments(total_frames,cuts,max_frames=20*FPS)
    root=Path(__file__).resolve().parents[1]
    sources=sorted(p for folder in ("eva_scene","eva_core","eva_video") for p in (root/folder).iterdir() if p.is_file() and p.suffix in (".py",".json",".txt"))
    font_paths=[FONT,BOLD,"/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
    key=make_key({"fps":FPS,"width":W,"height":H,"frames":total_frames,"cuts":cuts,
                  "timeline":lines,"events":events,"pillow":Image.__version__,"numpy":np.__version__,
                  "ffmpeg":subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0]},
                 [*sources,*font_paths,diag/"narration.wav",diag/"mixed.wav"])
    production_report,info=render_segmented(args.resume_dir,key,segments,frame_at,diag/"mixed.wav",target,W,H,FPS,state_at)
    savej(out/"production-report.json",production_report)
    thumbs=[]
    for f in sorted({round(i*(story_frames-1)/5) for i in range(6)}):
        im=frame_at(f);im.save(diag/f"frame-{f//FPS:03d}.png");thumbs.append(im.resize((384,216)))
    for i in range(CREDIT_PAGES):credit_frame(i*CREDIT_SECONDS*FPS).save(diag/f"credit-page-{i+1}.png")
    mark("render-complete")
    sheet=Image.new("RGB",(1152,432))
    for i,im in enumerate(thumbs):sheet.paste(im,((i%3)*384,(i//3)*216))
    sheet.save(out/"contact-sheet.png")
    video=next(s for s in info["streams"] if s["codec_type"]=="video")
    visual_ok=video["width"]==W and video["height"]==H and int(video["nb_frames"])==total_frames and len({im.tobytes() for im in thumbs})==len(thumbs)
    qa.report["visual_checks"]={"frame_count":video["nb_frames"],"resolution":[W,H],"distinct_sample_frames":len({im.tobytes() for im in thumbs}),"passed":visual_ok,"note":"automated checks, not aesthetic approval"}
    qa.report["source_all_passed"]=source_ok;qa.report["pacing"]=pacing;qa.save()
    # preserve a diagnostic preview without marking it as an approved final.
    run("ffmpeg","-y","-v","error","-ss",str(max(0,total/2-6)),"-i",target,"-t","12","-vf","scale=640:-2","-c:v","libx264","-preset","fast","-c:a","aac",diag/"diagnostic-preview.mp4")
    mark("final-qa-start")
    qa.verify_video(target,info,total,windows,[x["spoken_text"] for x in lines],voice)
    mark("final-qa-complete")
    savej(out/"performance.json",{"elapsed_by_stage_seconds":timings,"cache":qa.report["cache"]})
    if not source_ok or not visual_ok:
        target.unlink(missing_ok=True);qa.fail("Source ASR or visual checks failed");raise RuntimeError("Not approved")
    savej(out/"render-info.json",{"duration":total,"fps":FPS,"resolution":[W,H],"voices":doc["characters"],"dialogue_count":len(lines),"sfx_cues":len(events),"graphics":"procedural Pillow drawing; no image generation","music_and_sfx":"Attributed CC0 / CC BY 3.0 sound effects and ambience; no repetitive synthesized score","pacing":pacing,"audio_channels":2,"segments":len(segments),"credits_seconds":CREDIT_PAGES*CREDIT_SECONDS,"qa":"passed","commercial_voice_rights":"not certified"})
if __name__=="__main__":main()
