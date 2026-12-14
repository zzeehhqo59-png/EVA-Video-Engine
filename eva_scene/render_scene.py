"""Original code-only animated 180-second proof of concept, no image assets."""
import argparse, json, math, subprocess, sys, tempfile, bisect
from pathlib import Path
from functools import lru_cache
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont, features
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"eva_video"))
from voice_registry import synthesize, validate_manifest
from audio_integrity import mix_aligned
from verify_audio import VoiceQA

W,H,FPS,SR=1280,720,24,24000
DURATION=180
UNIT=SR//FPS
FONT="/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf"
BOLD="/usr/share/fonts/truetype/noto/NotoSansThai-Bold.ttf"
NAMES={"hero":"หลิน","girl":"เหมย","narrator":"ผู้บรรยาย"}
def run(*args): subprocess.run(list(map(str,args)),check=True)
def savej(path,obj): path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf8")
@lru_cache(maxsize=32)
def font(size,bold=False): return ImageFont.truetype(BOLD if bold else FONT,size)
def text(d,xy,s,size,fill,anchor="mm",bold=False):
    d.text(xy,s,fill=fill,font=font(size,bold),anchor=anchor)
def ease(x):
    x=max(0,min(1,x));return x*x*(3-2*x)
def decode(p):
    a=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(p),"-ac","1","-ar",str(SR),"-f","f32le","-"]),dtype="<f4").copy()
    if not 6000<=len(a)<=20*SR or not np.isfinite(a).all() or np.max(np.abs(a))<.005: raise ValueError("Invalid speech "+str(p))
    return a
def allocate(clips,weights):
    # frame aligned, audio-first, minimum gaps and full last hold; never cut speech.
    frames=[math.ceil(len(a)/UNIT) for a in clips]
    pauses=[18]*len(frames); pauses[-1]=48
    extra=DURATION*FPS-72-sum(frames)-sum(pauses)
    if extra<0: raise ValueError("Dialogue exceeds 180-second budget")
    w=np.asarray(weights,dtype=float); q=extra*w/w.sum()
    additions=np.floor(q).astype(int)
    for i in np.argsort(-(q-additions))[:extra-int(additions.sum())]: additions[i]+=1
    pos=72; windows=[]; ends=[]
    for n,p,x in zip(frames,pauses,additions):
        windows.append(pos*UNIT);pos+=n+p+int(x);ends.append(pos)
    if pos!=DURATION*FPS: raise RuntimeError("Timeline mismatch")
    return windows,ends
def synth_effect(name,seed):
    rng=np.random.default_rng(seed)
    lengths={"step":.25,"bell":2.5,"whoosh":.8,"impact":.6,"magic":2.4,"comedy":.8}
    n=int(lengths[name]*SR); t=np.arange(n)/SR
    noise=rng.normal(0,1,n); noise=np.convolve(noise,np.ones(9)/9,mode="same")
    if name=="bell":
        a=sum(np.sin(2*np.pi*f*t)*np.exp(-t*d)*g for f,d,g in [(420,1.6,.7),(643,2.4,.35),(1041,3.5,.18)])
    elif name=="whoosh": a=noise*np.sin(np.pi*t/t[-1])**2*2
    elif name=="impact": a=(np.sin(2*np.pi*(95*t-40*t*t))+.7*noise)*np.exp(-11*t)
    elif name=="magic": a=sum(np.sin(2*np.pi*(f*t+100*t*t))*np.exp(-t*1.4) for f in [330,495,660])/3
    elif name=="comedy": a=np.sin(2*np.pi*(530*t-250*t*t))*np.exp(-5*t)
    else: a=noise*np.exp(-18*t)*3
    a*=np.minimum(t/.012,1)*np.minimum((t[-1]-t)/.03,1)
    return a.astype(np.float32)*.19
def add(dst,at,a):
    m=min(len(dst)-at,len(a))
    if m>0: dst[at:at+m]+=a[:m]
def score_and_fx(events,n):
    bed=np.zeros(n,np.float32);fx=np.zeros(n,np.float32)
    rng=np.random.default_rng(7)
    # Original pentatonic plucked notes; no downloaded recordings.
    notes=[220,261.63,293.66,329.63,392,329.63,293.66,261.63]
    for i,at in enumerate(range(0,n,int(.83*SR))):
        t=np.arange(int(1.6*SR))/SR;f=notes[(i+(i//16)*2)%len(notes)]
        a=(np.sin(2*np.pi*f*t)+.28*np.sin(4*np.pi*f*t))*np.exp(-3*t)*np.minimum(t/.02,1)
        add(bed,at,a*.045)
    for i,e in enumerate(events): add(fx,e["sample"],synth_effect(e["asset"],i+9))
    return bed,fx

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
def sprite(role,face,pose,mouth,blink,step):
    im=Image.new("RGBA",(250,300));d=ImageDraw.Draw(im)
    ink="#303744";skin="#f4cfaa";hair="#263743" if role=="hero" else "#342d45"
    robe="#397b83" if role=="hero" else "#a65771";light="#80b5b5" if role=="hero" else "#d99aa6"
    gold="#dfb775";x=125;y=0
    # boots and flowing hanfu, arms with distinct action silhouettes
    stride=10 if step else -10
    for dx in [-20,20]:
        k=stride if dx<0 else -stride
        d.rounded_rectangle((x+dx-12+k,249,x+dx+13+k,285),radius=9,fill="#293940",outline=ink,width=3)
    poly(d,[(x-35,158),(x+35,158),(x+56,250),(x+10,258),(x,240),(x-10,258),(x-56,250)],robe,ink,4)
    poly(d,[(x-28,158),(x+3,185),(x+30,158),(x+18,207),(x-18,207)],light,ink,2)
    d.rectangle((x-35,205,x+35,218),fill=gold,outline=ink,width=2)
    if pose=="attack":
        poly(d,[(x+28,166),(x+88,135),(x+96,152),(x+52,196),(x+23,192)],light,ink,3)
        d.ellipse((x+83,133,x+103,154),fill=skin,outline=ink,width=2)
    else:
        poly(d,[(x+27,166),(x+58,185),(x+69,222),(x+40,226),(x+17,186)],light,ink,3)
        d.ellipse((x+44,215,x+63,237),fill=skin,outline=ink,width=2)
    poly(d,[(x-27,166),(x-54,185),(x-66,222),(x-39,227),(x-16,185)],light,ink,3)
    d.ellipse((x-61,216,x-42,237),fill=skin,outline=ink,width=2)
    # silhouette, face, asymmetric side-swept hair, bun and ribbon
    d.ellipse((46,31,204,190),fill=hair,outline=ink,width=4)
    d.ellipse((106,8,146,55),fill=hair,outline=ink,width=3)
    d.rounded_rectangle((99,37,151,47),radius=4,fill=gold)
    d.ellipse((56,56,194,185),fill=skin,outline=ink,width=4)
    poly(d,[(53,88),(59,56),(92,35),(143,38),(181,53),(196,92),(166,75),(150,112),(125,77),(95,99),(82,73)],hair,ink,2)
    if role=="girl":
        for xx in [50,188]:
            d.rounded_rectangle((xx-8,93,xx+8,178),radius=7,fill=hair)
            d.ellipse((xx-7,162,xx+7,176),fill=gold)
    for xx in [99,153]:
        if blink:d.arc((xx-11,118,xx+11,132),0,180,fill=ink,width=3)
        else:
            d.ellipse((xx-12,111,xx+12,140),fill="#fff3de",outline=ink,width=2)
            d.ellipse((xx-5,115,xx+8,138),fill="#35566b" if role=="hero" else "#75465f")
            d.ellipse((xx-3,116,xx+2,121),fill="white")
        d.line((xx-10,105,xx+10,103 if pose!="attack" else 110),fill=ink,width=3)
        d.ellipse((xx-18,145,xx-3,151),fill="#e6a28f")
    if mouth:d.ellipse((117,151,134,165),fill="#80494c",outline=ink,width=2)
    else:d.arc((117,150,134,160),0,180,fill=ink,width=2)
    if pose=="attack":d.line((207,142,231,73),fill="#e8e3c7",width=8);d.line((199,141,214,146),fill=gold,width=5)
    if face<0:im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return im

def draw_frame(base,t,lines,starts,ends,events,voice):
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
    hx,gx=435,830;hy=gy=527;hp=gp="idle";walking=False
    if beat=="arrival":hx=260+175*ease((t%10)/7);walking=True
    elif beat=="duel":
        gx=830-220*math.sin(math.pi*ease(phase));gp="attack";hx=435-85*math.sin(math.pi*phase);walking=True
    elif beat=="surprise":hx=435-80*math.sin(math.pi*phase);hy-=38*abs(math.sin(phase*math.pi));walking=True
    elif beat=="magic":hy-=10*abs(math.sin(t*2))
    elif beat=="ending":hx=435-70*ease(phase) if line["character"]=="hero" else 365;walking=True
    for x,y,role,face,p in [(hx,hy,"hero",1,hp),(gx,gy,"girl",-1,gp)]:
        d.ellipse((x-58,y-8,x+58,y+15),fill="#63716d")
        bob=round((4 if walking else 1.7)*math.sin(t*(13 if walking else 3)+x))
        m=False
        if talk and line["character"]==role:
            at=int(t*SR);chunk=voice[max(0,at-480):at+480]
            m=bool(len(chunk) and np.sqrt(np.mean(chunk**2))>.012)
        sp=sprite(role,face,p,m,int((t+x*.013)%4.6<.12),int(walking and (int(t*7)%2==1)))
        im.paste(sp,(round(x-125),round(y-284+bob)),sp)
    d=ImageDraw.Draw(im)
    # timed action effects: gold aura, slash arcs, impact and floating sparks.
    if beat in ("duel","magic","surprise"):
        cx,cy=(hx,hy-115) if beat!="duel" else (gx-90,gy-120)
        for k in range(3):
            r=40+((t*65+k*55)%155)
            if beat=="duel":d.arc((cx-r,cy-r,cx+r,cy+r),205,340,fill="#e7f2db",width=3)
            elif beat=="magic":d.ellipse((cx-r,cy-r,cx+r,cy+r),outline="#eac76c",width=2)
        for k in range(12):
            a=k*math.tau/12+t*.7;r=65+45*math.sin(t*2+k)
            px=cx+math.cos(a)*r;py=cy+math.sin(a)*r
            d.ellipse((px-2,py-2,px+2,py+2),fill="#f9e1a6")
    # restrained cinematic framing; dialogue only while relevant.
    d.rectangle((0,0,W,35),fill="#17272e");d.rectangle((0,655,W,H),fill="#17272e")
    if f<72:
        text(d,(640,95),"ประลองครั้งแรก",46,"#f8e7b9",bold=True)
        text(d,(640,150),"EVA • CODE ANIMATION TEST",20,"#e8d6a8")
    if talk:
        s=line["display_text"];size=32
        while d.textlength(s,font=font(size))>1100 and size>18:size-=1
        text(d,(640,687),NAMES[line["character"]]+"  |  "+s,size,"#f8eed8")
    elif beat=="ending" and t>177:
        text(d,(640,685),"จบฉากทดลอง",26,"#f8eed8")
    return im

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",default="output-scene");args=ap.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True);diag=out/"diagnostics";diag.mkdir(exist_ok=True)
    doc=validate_manifest(json.loads(Path(__file__).with_name("scene.json").read_text(encoding="utf8")))
    if not features.check_feature("raqm"):raise RuntimeError("RAQM required")
    lines=[];cues=[]
    for scene in doc["scenes"]:
        for line in scene["dialogue"]:lines.append(dict(line,beat=scene["id"],voice=doc["characters"][line["character"]]))
        cues.extend(scene["sfx"])
    qa=VoiceQA(out,SR);clips=[];source_ok=True
    with tempfile.TemporaryDirectory() as td:
        for line in lines:
            a=None;passed=False
            for attempt in range(3):
                p=Path(td)/f"{line['id']}-{attempt}.wav"
                synthesize(line["spoken_text"],line["voice"],p)
                a=decode(p)
                sf.write(diag/f"{line['id']}-try{attempt+1}.wav",a,SR,subtype="PCM_16")
                if qa.check(a,line["spoken_text"],f"source-{line['id']}-try{attempt+1}"):passed=True;break
            if not passed:source_ok=False
            clips.append(a)
    samples,ends=allocate(clips,[x["weight"] for x in lines]);starts=[x//UNIT for x in samples]
    n=DURATION*SR;voice=np.zeros(n,np.float32);windows=[]
    for line,a,pos in zip(lines,clips,samples):
        add(voice,pos,a);line["start_sample"]=pos;line["end_sample"]=pos+len(a);line["end_frame"]=math.ceil((pos+len(a))/UNIT)
        windows.append((pos/SR,(pos+len(a))/SR))
    byid={l["id"]:l for l in lines}
    events=[dict(c,sample=byid[c["after_line"]]["end_sample"]+round(c["offset_seconds"]*SR)) for c in cues]
    bed,fx=score_and_fx(events,n);mixed=mix_aligned(voice,bed+fx,SR)
    for name,a in [("narration",voice),("music",bed),("effects",fx),("mixed",mixed)]:sf.write(diag/(name+".wav"),a,SR,subtype="PCM_16")
    savej(diag/"timeline.json",{"duration":DURATION,"fps":FPS,"sample_rate":SR,"lines":lines,"events":events})
    base=background();target=out/"scene-180s.mp4"
    p=subprocess.Popen(["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-i",str(diag/"mixed.wav"),"-c:v","libx264","-threads","4","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-ar","48000","-b:a","160k","-movflags","+faststart","-t",str(DURATION),str(target)],stdin=subprocess.PIPE)
    thumbs=[]
    try:
        for f in range(DURATION*FPS):
            im=draw_frame(base,f/FPS,lines,starts,ends,events,voice)
            if f% (30*FPS)==0:
                im.save(diag/f"frame-{f//FPS:03d}.png");thumbs.append(im.resize((384,216)))
                print(f"Rendered {f//FPS}s / {DURATION}s",flush=True)
            p.stdin.write(im.tobytes())
        p.stdin.close()
        if p.wait()!=0:raise RuntimeError("FFmpeg failed")
    finally:
        if p.poll() is None:p.kill();p.wait()
    sheet=Image.new("RGB",(1152,432))
    for i,im in enumerate(thumbs):sheet.paste(im,((i%3)*384,(i//3)*216))
    sheet.save(out/"contact-sheet.png")
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(target)]))
    video=next(s for s in info["streams"] if s["codec_type"]=="video")
    visual_ok=video["width"]==W and video["height"]==H and int(video["nb_frames"])==DURATION*FPS and len({im.tobytes() for im in thumbs})==len(thumbs)
    qa.report["visual_checks"]={"frame_count":video["nb_frames"],"resolution":[W,H],"distinct_sample_frames":len({im.tobytes() for im in thumbs}),"passed":visual_ok,"note":"automated checks, not aesthetic approval"}
    qa.report["source_all_passed"]=source_ok;qa.save()
    # preserve a diagnostic preview without marking it as an approved final.
    run("ffmpeg","-y","-v","error","-ss","75","-i",target,"-t","12","-vf","scale=640:-2","-c:v","libx264","-preset","fast","-c:a","aac",diag/"diagnostic-preview.mp4")
    qa.verify_video(target,info,DURATION,windows,[x["spoken_text"] for x in lines],voice)
    if not source_ok or not visual_ok:
        target.unlink(missing_ok=True);qa.fail("Source ASR or visual checks failed");raise RuntimeError("Not approved")
    savej(out/"render-info.json",{"duration":DURATION,"fps":FPS,"resolution":[W,H],"voices":doc["characters"],"dialogue_count":len(lines),"sfx_cues":len(events),"graphics":"procedural Pillow drawing; no image generation","music_and_sfx":"procedural original synthesis","qa":"passed","commercial_voice_rights":"not certified"})
if __name__=="__main__":main()
