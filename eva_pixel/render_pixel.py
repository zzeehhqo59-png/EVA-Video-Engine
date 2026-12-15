"""EVA RPG Pixel demo. Only external, original CC0 art; audio-first story timeline."""
import argparse,bisect,json,math,os,sys,tempfile,subprocess
from dataclasses import dataclass,replace
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageEnhance,ImageFilter,ImageFont,features
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
for path in (ROOT/"eva_scene",ROOT/"eva_video",ROOT/"eva_core"):sys.path.insert(0,str(path))
from vendor_art import verify
from voice_registry import synthesize,validate_manifest
from speech_cache import SpeechCache,cache_key
from verify_audio import VoiceQA
from recorded_sfx import prepare,mix
from production import plan_segments,render_segmented,make_key
from text_guard import select_font,coverage,missing
W,H,FPS,SR=1280,720,24,24000
UNIT=SR//FPS
TILE=16
NAMES={"lin":"หลิน","mei":"เหมย","narrator":"ผู้บรรยาย"}
CREDITS=12
ACTIONS={"hold","enter","turn_mei","approach","ready_mei","ready_lin","square","gong","lin_strike","dodge_mei","mei_strike","lin_retreat","clash","lin_probe","dodge_lin","mei_retreat","charge","power_slash","final_step","lower","exit"}
SHOTS={"wide","two","lin","mei","follow"}
FONT="/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf"
BOLD="/usr/share/fonts/truetype/noto/NotoSansThai-Bold.ttf"
LATIN="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
def save(path,data):Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
def clamp(u):return max(0.,min(1.,u))
def smooth(u):u=clamp(u);return u*u*(3-2*u)
def lerp(a,b,u):return a+(b-a)*u
@lru_cache(maxsize=64)
def font_file(path,size):
    return ImageFont.truetype(path,size,layout_engine=ImageFont.Layout.RAQM)
@lru_cache(maxsize=512)
def text_runs(content,bold=False):
    # Keep each contiguous Thai run intact for RAQM shaping, including
    # vowels and tone marks. Prefer one complete font when possible.
    paths=(BOLD if bold else FONT,LATIN)
    try:return ((content,select_font(content,paths)),)
    except ValueError:pass
    runs=[]
    for c in content:
        path=select_font(c,paths)
        if runs and runs[-1][1]==path:runs[-1]=(runs[-1][0]+c,path)
        else:runs.append((c,path))
    return tuple(runs)
@lru_cache(maxsize=1024)
def text_layout(s,size,bold=False):
    runs=tuple((part,font_file(path,size)) for part,path in text_runs(s,bold))
    w=sum(f.getlength(part) for part,f in runs)
    boxes=[f.getbbox(part,anchor="ls") for part,f in runs]
    top=min((b[1] for b in boxes),default=0)
    bottom=max((b[3] for b in boxes),default=0)
    return runs,w,top,bottom
def text(d,xy,s,size=30,fill="#f3ead6",bold=False,anchor="mm"):
    runs,w,top,bottom=text_layout(s,size,bold)
    x,y=xy
    if anchor=="mm":x-=w/2
    elif anchor!="lm":raise ValueError("Unsupported text anchor")
    y-=(top+bottom)/2
    for part,f in runs:
        d.text((x,y),part,font=f,fill=fill,anchor="ls")
        x+=f.getlength(part)
@lru_cache(maxsize=256)
def subtitle_layout(s,max_width=1160):
    # Fit whole line first, then wrap at existing whitespace or Thai
    # word boundaries. Never split combining marks or delete text.
    for size in range(34,23,-1):
        if text_layout(s,size)[1]<=max_width:return (s,),size
    from pythainlp.tokenize import word_tokenize
    words=word_tokenize(s,engine="newmm",keep_whitespace=True)
    if "".join(words)!=s:raise ValueError("Subtitle tokenizer changed text")
    for size in range(30,19,-1):
        rows=[];line=""
        for word in words:
            if line and text_layout(line+word,size)[1]>max_width:
                rows.append(line.rstrip());line=word.lstrip()
            else:line+=word
        if line:rows.append(line.rstrip())
        if len(rows)<=2 and all(text_layout(r,size)[1]<=max_width for r in rows):return tuple(rows),size
    raise ValueError("Subtitle overflow: "+s)
def fitted(d,s,max_width=1160):
    return subtitle_layout(s,max_width)
def draw_subtitle(d,s):
    rows,size=subtitle_layout(s)
    for i,row in enumerate(rows):
        text(d,(640,681+(i-(len(rows)-1)/2)*34),row,size)
def load_story():
    doc=validate_manifest(json.loads((HERE/"story.json").read_text(encoding="utf8")))
    lines=[]
    for scene in doc["scenes"]:
        for l in scene["dialogue"]:
            if l["action"] not in ACTIONS or l["shot"] not in SHOTS:raise ValueError("Unknown action or shot")
            # Mai yamok can make Thai TTS repeat an entire phrase. Spoken text
            # must be expanded explicitly by the author; display text stays original.
            if "ๆ" in l["spoken_text"]:
                raise ValueError("Unexpanded Thai repetition mark in spoken_text: "+l["id"])
            lines.append(dict(l,beat=scene["id"],chapter=scene["title"],voice=doc["characters"][l["character"]]))
    if len({l["id"] for l in lines})!=len(lines):raise ValueError("Duplicate dialogue")
    return doc,lines
class Art:
    def __init__(self):
        self.root=verify()
        self.img={p.stem:Image.open(p).convert("RGBA") for p in self.root.glob("*.png")}
        self.world=self.stage()
    def tile(self,name,x,y):
        im=self.img[name];box=(x*TILE,y*TILE,(x+1)*TILE,(y+1)*TILE)
        if box[2]>im.width or box[3]>im.height:raise ValueError("Atlas tile outside original art: "+str((name,x,y)))
        return im.crop(box)
    def stage(self):
        # Layout is original, every visible terrain/building pixel is from the
        # source atlas. Atlas indices checked against upstream map example.
        world=Image.new("RGBA",(32*TILE,20*TILE))
        for y in range(20):
            for x in range(32):
                if 7<=y<=12:
                    xx=0 if x==0 else 2 if x==31 else 1
                    yy=7 if y==7 else 9 if y==12 else 8
                else:xx,yy=([0,0,1,3,4][(x*7+y*3)%5],12)
                world.alpha_composite(self.tile("floor",xx,yy),(x*TILE,y*TILE))
        # Source building groups taken from actual atlas coordinates referenced
        # by the creator's sample village (not repainted or generated art).
        for dx,dy,sx,sy,cols,rows in [(2,1,16,5,4,5),(12,1,12,6,4,5),(23,1,16,5,4,5),(28,2,14,0,3,5),
                                      (1,15,12,6,4,5),(27,15,16,5,4,5)]:
            for row in range(rows):
                for col in range(cols):
                    world.alpha_composite(self.tile("village",sx+col,sy+row),((dx+col)*TILE,(dy+row)*TILE))
        # Night-grade original pixels. No new character/terrain drawing.
        rgb=world.convert("RGB")
        return Image.blend(rgb,Image.new("RGB",rgb.size,(24,36,65)),.24).convert("RGBA")
    @lru_cache(maxsize=256)
    def sprite(self,role,direction,row,ability=False):
        sheet=self.img[role];cw,ch=sheet.width//4,sheet.height//7
        col=2 if ability else {"down":0,"up":1,"left":2,"right":3}[direction]
        im=sheet.crop((col*cw,row*ch,(col+1)*cw,(row+1)*ch))
        if im.getbbox() is None:raise ValueError(f"Missing original pose: {role} {direction} {row}")
        return im
    def actor(self,im,role,x,y,direction,mode,age,armed,glow=0):
        # Source sheet: 4 directions × 7 rows; walk 0..3, attack 4,
        # ability column 2 row 6, per author's original animation table.
        row=int(age*6)%4 if mode=="walk" else 4 if mode=="attack" else 6 if mode=="charge" else 0
        sp=self.sprite(role,direction,row,mode=="charge")
        shadow=self.img["shadow"]
        im.alpha_composite(shadow,(round(x-shadow.width/2),round(y-shadow.height/2)))
        blade=None;blade_xy=None
        if armed:
            # Original weapon art, rigidly transformed around its center.
            base={"down":0,"right":90,"up":180,"left":-90}[direction]
            swing=80*(2*smooth(age/.46)-1) if mode=="attack" else 0
            angle=base+swing
            theta=math.radians(angle)
            blade=self.img["sword"].rotate(angle,Image.Resampling.NEAREST,expand=True)
            bx=x+math.sin(theta)*10;by=y+math.cos(theta)*8-6
            blade_xy=(round(bx-blade.width/2),round(by-blade.height/2))
        if blade is not None and direction=="up":im.alpha_composite(blade,blade_xy)
        im.alpha_composite(sp,(round(x-sp.width/2),round(y-sp.height/2-6)))
        if blade is not None and direction!="up":
            if glow>0:
                layer=Image.new("RGBA",im.size);layer.alpha_composite(blade,blade_xy)
                alpha=layer.getchannel("A").filter(ImageFilter.GaussianBlur(2)).point(lambda v:min(180,round(v*glow*3)))
                light=Image.new("RGBA",im.size,(145,220,255,0));light.putalpha(alpha);im.alpha_composite(light)
            im.alpha_composite(blade,blade_xy)
@dataclass(frozen=True)
class State:
    lin:float=132
    mei:float=308
    lin_y:float=159
    mei_y:float=159
    la:bool=False
    ma:bool=False
    ld:str="right"
    md:str="left"
def destination(s,a):
    if a=="enter":return replace(s,lin=214,ld="right")
    if a=="approach":return replace(s,lin=260,ld="right",md="left")
    if a=="turn_mei":return replace(s,md="left")
    if a=="ready_lin":return replace(s,la=True)
    if a=="ready_mei":return replace(s,ma=True)
    if a=="square":return replace(s,lin=250,mei=308,lin_y=159,mei_y=159,ld="right",md="left")
    if a=="lin_strike":return replace(s,lin=s.mei-23,lin_y=s.mei_y,ld="right",la=True)
    if a=="dodge_mei":return replace(s,mei=min(360,s.mei+15),mei_y=147,md="left")
    if a=="mei_strike":return replace(s,mei=s.lin+23,mei_y=s.lin_y,md="left",ma=True)
    if a=="lin_retreat":return replace(s,lin=max(174,s.lin-36))
    if a=="clash":return replace(s,lin=max(174,s.lin-19),mei=s.mei+9)
    if a=="lin_probe":return replace(s,lin=s.mei-34,lin_y=s.mei_y)
    if a=="dodge_lin":return replace(s,lin=max(174,s.lin-12),lin_y=177)
    if a=="mei_retreat":return replace(s,mei=min(370,s.mei+31))
    if a=="charge":return replace(s,ma=True)
    if a=="power_slash":return replace(s,lin=max(174,s.lin-18),lin_y=177,ma=True)
    if a=="final_step":return replace(s,lin=s.mei-25,mei=min(400,s.mei+24),lin_y=159,mei_y=159)
    if a=="lower":return replace(s,la=False,ma=False)
    if a=="exit":return replace(s,lin=148,ld="left",la=False)
    return s
def compile_timeline(lines,clips):
    start=36;state=State();timeline=[];events=[]
    for i,(line,audio) in enumerate(zip(lines,clips)):
        end_sample=start*UNIT+len(audio)
        speech_end=math.ceil(end_sample/UNIT)
        action=line["action"];target=destination(state,action)
        action_start=start+3
        action_frames=round({"enter":3.2,"exit":3.5,"approach":2.0,"square":1.6,"lin_probe":1.5,
                             "charge":1.5,"power_slash":1.2,"lin_strike":.90,"mei_strike":.90,"clash":.85,
                             "final_step":1.5}.get(action,.8)*FPS)
        stop=max(speech_end+(24 if i==len(lines)-1 else 12),action_start+action_frames+8)
        row=dict(line,start=start,speech_end=speech_end,end=stop,end_sample=end_sample,
                 action_start=action_start,action_frames=action_frames,before=state.__dict__,after=target.__dict__)
        timeline.append(row)
        def cue(role,f):
            events.append({"asset":role,"sample":int(f)*UNIT,"line":line["id"]})
        if action=="gong":cue("gong",action_start)
        if action in ("ready_lin","ready_mei"):cue("blade",action_start)
        if action in ("lin_strike","mei_strike","power_slash"):
            cue("whoosh",action_start+round(action_frames*.55))
            if action=="power_slash":cue("magic",action_start+round(action_frames*.35))
        if action=="clash":cue("clash",action_start+round(action_frames*.42))
        if action=="charge":cue("magic",action_start)
        if action in ("dodge_lin","dodge_mei","lin_retreat","mei_retreat","clash","power_slash","final_step","enter","exit","approach","square","lin_probe"):
            distance=max(math.hypot(target.lin-state.lin,target.lin_y-state.lin_y),math.hypot(target.mei-state.mei,target.mei_y-state.mei_y))
            if distance>2:
                count=max(1,min(8,round(distance/13)))
                for k in range(count):cue("step",action_start+round(action_frames*(k+.35)/count))
        state=target;start=stop
    events.sort(key=lambda x:x["sample"])
    return timeline,events,start
class Film:
    def __init__(self,art,timeline,doc,story_end):
        self.art=art;self.lines=timeline;self.starts=[l["start"] for l in timeline];self.doc=doc;self.end=story_end
        self.credit_pages=[self.credit(0),self.credit(1),self.credit(2)]
        # All original frames rendered before loading speech models in preflight.
    def at(self,f):
        i=max(0,bisect.bisect_right(self.starts,f)-1);l=self.lines[i]
        a=State(**l["before"]);b=State(**l["after"]);age=(f-l["action_start"])/FPS
        u=clamp((f-l["action_start"])/l["action_frames"]);q=smooth(u)
        x,y=lerp(a.lin,b.lin,q),lerp(a.mei,b.mei,q)
        ly,my=lerp(a.lin_y,b.lin_y,q),lerp(a.mei_y,b.mei_y,q)
        active=0<=age<l["action_frames"]/FPS
        act=l["action"]
        lm="walk" if active and (a.lin,a.lin_y)!=(b.lin,b.lin_y) else "idle"
        mm="walk" if active and (a.mei,a.mei_y)!=(b.mei,b.mei_y) else "idle"
        if active and act in ("lin_strike","clash") and .42<u<.94:lm="attack"
        if active and act in ("mei_strike","clash","power_slash") and .35<u<.94:mm="attack"
        if active and act=="charge":mm="charge"
        if active and act=="power_slash":
            # A short retreat, not a teleport; weapon remains parented to Mei.
            lm="walk"
        ld=b.ld if f>=l["action_start"] else a.ld;md=b.md if f>=l["action_start"] else a.md
        return l,(x,ly,ld,lm,b.la if f>=l["action_start"] else a.la),(y,my,md,mm,b.ma if f>=l["action_start"] else a.ma),max(0,age),u,active
    def state(self,f):
        l,a,b,age,u,active=self.at(min(f,self.end-1));return {"line":l["id"],"lin":a,"mei":b,"action_progress":round(u,6)}
    def credit(self,page):
        im=Image.new("RGB",(W,H),"#111d2d");d=ImageDraw.Draw(im)
        text(d,(640,92),self.doc["title"],46,bold=True)
        d.line((210,146,1070,146),fill="#c4a76a",width=2)
        if page==0:
            rows=["EVA VIDEO ENGINE  /  RPG PIXEL DEMO","บทภาพยนตร์และการกำกับภาพด้วยโค้ด","เสียงพากย์ Thai Som / NewVoice","สิทธิ์เชิงพาณิชย์ของโมเดลเสียงยังไม่รับรอง"]
        elif page==1:
            rows=["PIXEL ART  —  Ninja Adventure Asset Pack","Pixel-boy and AAA  /  CC0 1.0","https://pixel-boy.itch.io/ninja-adventure-asset-pack","Original artwork, composed and color-graded"]
        else:
            rows=["SOUND EFFECTS","Kenney / StarNinjas / artisticdude / rubberduck","Tuomo Untinen (Reemax) — CC BY 3.0","Stephan (PDSounds), Ocaasi / Marble Toast — CC0","Full licenses and sources: accompanying attribution files"]
        for j,s in enumerate(rows):text(d,(640,220+j*67),s,28 if page==0 else 24)
        return im
    def frame(self,f):
        if f>=self.end:return self.credit_pages[min(2,(f-self.end)//(4*FPS))]
        l,a,b,age,u,active=self.at(f);world=self.art.world.copy()
        glow=math.sin(math.pi*u) if active and l["action"] in ("charge","power_slash") else 0
        for role,p in sorted((("lin",a),("mei",b)),key=lambda x:x[1][1]):
            self.art.actor(world,role,*p[:4],age,p[4],glow if role=="mei" else 0)
        x,y=a[0],b[0];shot=l["shot"]
        if shot=="wide":cw,ch,cx,cy=320,180,(x+y)/2,145
        elif shot in ("lin","mei"):
            p=a if shot=="lin" else b;cw,ch,cx,cy=128,72,p[0],p[1]-7
        elif shot=="follow":
            cw,ch,cx,cy=192,108,a[0]+(16 if a[2]=="right" else -16),a[1]-10
        else:
            cw=192 if abs(x-y)>110 else 160;ch=cw*9//16;cx=(x+y)/2;cy=(a[1]+b[1])/2-12
        left=max(0,min(world.width-cw,round(cx-cw/2)));top=max(0,min(world.height-ch,round(cy-ch/2)))
        im=world.crop((left,top,left+cw,top+ch)).convert("RGB").resize((W,H),Image.Resampling.NEAREST)
        d=ImageDraw.Draw(im)
        d.rectangle((0,0,W,38),fill="#111d2d");d.rectangle((0,642,W,H),fill="#111d2d")
        if f<36:
            text(d,(640,95),self.doc["title"],46,bold=True)
        text(d,(26,19),l["chapter"],20,"#dbc594",anchor="lm")
        if l["start"]<=f<l["speech_end"]:
            s=NAMES[l["character"]]+" : "+l["display_text"]
            draw_subtitle(d,s)
        return im
def decode(path):
    a=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-ac","1","-ar",str(SR),"-f","f32le","-"],timeout=60),dtype="<f4").copy()
    if not 6000<=len(a)<=20*SR or not np.isfinite(a).all() or np.max(np.abs(a))<.005:raise ValueError("Invalid Thai speech")
    return a
def preflight(doc,lines,art,out):
    # Preflight visual pipeline with synthetic durations ONLY (no fake speech).
    dummy=[np.ones(SR*4,np.float32) for _ in lines];tl,_,end=compile_timeline(lines,dummy)
    film=Film(art,tl,doc,end)
    test=ImageDraw.Draw(Image.new("RGB",(W,H)))
    for l in lines:fitted(test,NAMES[l["character"]]+" : "+l["display_text"])
    thumbs=[]
    for action in ("enter","square","lin_strike","charge","power_slash","exit"):
        l=next(x for x in tl if x["action"]==action)
        im=film.frame(l["action_start"]+round(l["action_frames"]*.65))
        assert im.size==(W,H)
        thumbs.append(im.resize((640,360),Image.Resampling.NEAREST))
    sheet=Image.new("RGB",(1280,1080))
    for i,im in enumerate(thumbs):sheet.paste(im,((i%2)*640,(i//2)*360))
    sheet.save(out/"pixel-preflight.png")
    print("Visual preflight passed",len(lines),"dialogue lines",flush=True)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",default="output-pixel");ap.add_argument("--preview-only",action="store_true");args=ap.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True);diag=out/"diagnostics";diag.mkdir(exist_ok=True)
    if not features.check_feature("raqm"):raise RuntimeError("Thai RAQM shaping required")
    doc,lines=load_story();art=Art();preflight(doc,lines,art,out)
    if args.preview_only:return
    import soundfile as sf
    bank,ambient=prepare(diag/"source-sfx",SR)
    qa=VoiceQA(out,SR);cache=SpeechCache(os.getenv("EVA_SPEECH_CACHE",".eva-cache/speech"));clips=[]
    with tempfile.TemporaryDirectory() as td:
        for line in lines:
            key=cache_key(line["spoken_text"],line["voice"],SR);a=cache.load(key,SR)
            ok=a is not None and qa.check(a,line["spoken_text"],"source-"+line["id"]+"-cache")
            if not ok:
                if a is not None:cache.invalidate(key)
                for attempt in range(3):
                    p=Path(td)/(line["id"]+".wav")
                    synthesize(line["spoken_text"],line["voice"],p);a=decode(p)
                    sf.write(diag/(line["id"]+".wav"),a,SR,subtype="PCM_16")
                    if qa.check(a,line["spoken_text"],"source-"+line["id"]+"-"+str(attempt+1)):
                        cache.save(key,a);ok=True;break
            if not ok:qa.fail("Source speech failed: "+line["id"]);raise RuntimeError("Source speech failed; no approved movie")
            clips.append(a)
    timeline,events,end=compile_timeline(lines,clips);total=end+CREDITS*FPS
    seconds=total/FPS
    if seconds>420:raise ValueError("Demo exceeds 7-minute safety ceiling; revise script")
    voice=np.zeros(total*UNIT,np.float32);windows=[]
    for l,a in zip(timeline,clips):
        p=l["start"]*UNIT;voice[p:p+len(a)]=a;windows.append((p/SR,(p+len(a))/SR))
    bed,fx,mixed=mix(voice,events,bank,ambient,SR)
    mixed[-SR:]*=np.linspace(1,0,SR,dtype=np.float32)[:,None]
    sf.write(diag/"mixed.wav",mixed,SR,subtype="PCM_16")
    sf.write(diag/"narration.wav",voice,SR,subtype="PCM_16")
    save(diag/"timeline.json",{"fps":FPS,"sample_rate":SR,"lines":timeline,"events":events,"duration_seconds":seconds})
    film=Film(art,timeline,doc,end)
    cuts=[l["start"] for i,l in enumerate(timeline) if i and l["beat"]!=timeline[i-1]["beat"]]+[end]
    sources=[*HERE.glob("*.py"),*HERE.glob("*.json"),*art.root.glob("*.png"),ROOT/"eva_scene"/"production.py",ROOT/"eva_scene"/"recorded_sfx.py",ROOT/"eva_video"/"verify_audio.py",ROOT/"eva_core"/"text_guard.py",Path(FONT),Path(BOLD),Path(LATIN),diag/"mixed.wav",diag/"narration.wav"]
    key=make_key({"timeline":timeline,"fps":FPS,"resolution":[W,H]},sorted(sources))
    target=out/"EVA-RPG-Pixel-Demo.mp4"
    report,info=render_segmented(".eva-cache/pixel-render",key,plan_segments(total,cuts,max_frames=20*FPS),film.frame,diag/"mixed.wav",target,W,H,FPS,film.state)
    save(out/"production-report.json",report)
    samples=[]
    for beat in doc["scenes"]:
        l=next(x for x in timeline if x["beat"]==beat["id"] and x["action"]!="hold")
        samples.append(film.frame(min(l["end"]-1,l["action_start"]+round(l["action_frames"]*.65))).resize((640,360),Image.Resampling.NEAREST))
    sheet=Image.new("RGB",(1280,1080))
    for i,im in enumerate(samples):sheet.paste(im,((i%2)*640,(i//2)*360))
    sheet.save(out/"contact-sheet.png")
    # Preserve explicitly unapproved excerpt for visual review, even if ASR fails.
    combat=next(l for l in timeline if l["action"]=="clash")
    subprocess.run(["ffmpeg","-y","-v","error","-ss",str(max(0,combat["start"]/FPS-3)),"-i",str(target),"-t","15","-c:v","libx264","-preset","veryfast","-c:a","aac","-movflags","+faststart",str(diag/"duel-review-not-approved.mp4")],check=True)
    qa.report["cache"]={"hits":cache.hits,"misses":cache.misses}
    qa.report["duration_target"]={"seconds":300,"actual":seconds,"within_10_percent":270<=seconds<=330,"no_padding":True}
    qa.save()
    qa.verify_video(target,info,seconds,windows,[l["spoken_text"] for l in lines],voice)
    (out/"ART-ATTRIBUTION.md").write_text((art.root/"ATTRIBUTION.md").read_text(),encoding="utf8")
    (out/"SFX-ATTRIBUTION.md").write_text((ROOT/"assets"/"sfx"/"ATTRIBUTION.md").read_text(),encoding="utf8")
    save(out/"render-info.json",{"duration_seconds":seconds,"target_seconds":300,"within_10_percent":270<=seconds<=330,"dialogue":len(lines),"sfx_cues":len(events),"fps":FPS,"resolution":[W,H],"art":"original external PNG sheets and tiles only","technical_qa":"passed","visual_approval":False,"commercial_voice_rights":"not certified"})
if __name__=="__main__":main()
