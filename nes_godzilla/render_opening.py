"""NES Godzilla: independent vertical critical-preview renderer using EVA voice/QC."""
import argparse, json, math, subprocess, sys, urllib.request, hashlib, io
from pathlib import Path
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont, features
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"eva_video"))
from voice_registry import synthesize
from verify_audio import VoiceQA
from audio_integrity import mix_aligned
W,H,FPS,SR=1080,1920,30,24000
SOURCE="https://allone-works.com/ngc/index.php/2015/06/09/chapter-1-earth-mars/"
IMAGE="https://allone-works.com/ngc/wp-content/uploads/2015/06/gezoraglitch.png"
SCENES=[
 {"label":"01 / OPENING","heading":"NES GODZILLA","lines":["เมื่อเกมที่คุ้นเคย","เริ่มกลายเป็นสิ่งแปลกปลอม"],"speech":"ความน่ากลัวของเกมเก่า อาจไม่ได้อยู่ที่สิ่งที่เราเห็น แต่อยู่ที่สิ่งที่ไม่ควรจะเกิดขึ้น","art":False},
 {"label":"02 / EARTH & MARS","heading":"ความผิดปกติ","lines":["ความทรงจำที่คุ้นเคย","กลายเป็นความไม่แน่นอน"],"speech":"เรื่องนี้เป็นเรื่องแต่งจากอินเทอร์เน็ต จุดเริ่มต้นคือเกมเก่าของนินเทนโด แต่แล้วเกมที่คุ้นเคยก็เริ่มเปลี่ยนไป","art":True},
 {"label":"03 / VISUAL EVIDENCE","heading":"ภาพที่เสียหาย","lines":["สีแดงและตัวอักษรที่ผิดเพี้ยน","ทำให้เราไม่แน่ใจว่าเกิดอะไรขึ้น"],"speech":"ลองมองดูภาพบนหน้าจอ สีแดงและสีดำทำให้ภาพดูผิดปกติ ราวกับมีบางอย่างกำลังเปลี่ยนไป","art":True},
 {"label":"04 / THE HORROR","heading":"สิ่งที่ควรจะปลอดภัย","lines":["ความหลอนเกิดจากการทำลาย","กฎของโลกที่เรารู้จัก"],"speech":"ภาพจากเกมเป็นส่วนสำคัญของเรื่องแต่งนี้ มันทำให้เราเริ่มสงสัยว่า เกมนี้มีอะไรผิดปกติ","art":True}
]
# Natural phrase boundaries; keep on-screen title and original author credit unchanged.
# The spoken intro avoids stacking difficult foreign names into one breath.
class OpeningVoiceQA(VoiceQA):
    MAX_CER=.08
    def check(self,a,expected,label):
        base=super().check(a,expected,label)
        from verify_audio import norm
        check=self.report["checks"][-1]
        target,actual=norm(expected),norm(check["recognized"])
        ending_ok=bool(target) and actual.endswith(target[-6:])
        ok=bool(base and check["character_error_rate"]<=self.MAX_CER and ending_ok)
        check.update({"opening_max_cer":self.MAX_CER,"opening_ending_ok":ending_ok,"passed":ok})
        self.save()
        print(json.dumps({"label":label,"strict_opening_passed":ok,"ending_ok":ending_ok,"character_error_rate":check["character_error_rate"]},ensure_ascii=False),flush=True)
        return ok

def speech_parts(s,attempt):
    # First two attempts use independent clauses; final attempt retains context
    # in a single synthesis call if clause synthesis causes a recognition error.
    return s.split(" ") if attempt<2 else [s]

def run(*cmd):
    subprocess.run([str(x) for x in cmd],check=True)
def decode(p):
    a=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(p),"-ac","1","-ar",str(SR),"-f","f32le","-"]),dtype="<f4").copy()
    if not len(a) or not np.isfinite(a).all() or np.max(np.abs(a))<.005: raise ValueError("Silent/invalid audio")
    return a
from functools import lru_cache

@lru_cache(maxsize=128)
def font(n,bold=False,latin=False):
    if latin:
        p="/usr/share/fonts/truetype/dejavu/DejaVuSansMono"+("-Bold" if bold else "")+".ttf"
    else:
        p="/usr/share/fonts/truetype/noto/NotoSansThai-"+("Bold" if bold else "Regular")+".ttf"
    return ImageFont.truetype(p,n,layout_engine=ImageFont.Layout.RAQM)

@lru_cache(maxsize=512)
def glyph_signature(fsize,bold,latin,ch):
    mask=font(fsize,bold,latin).getmask(ch)
    return mask.size,bytes(mask)

def validate_glyphs(s,n,bold,latin):
    missing=glyph_signature(n,bold,latin,chr(0x10FFFF))
    for ch in set(s):
        if ch.isspace():
            continue
        if glyph_signature(n,bold,latin,ch)==missing:
            raise ValueError(f"Missing glyph U+{ord(ch):04X} in {'Latin' if latin else 'Thai'} font: {s}")

def text(d,y,s,n,color="#e5e1db",bold=False,latin=False):
    # Select Latin automatically even when the caller forgot the flag.
    # Keep Thai shaping intact; reject unsupported glyphs instead of drawing tofu.
    latin=latin or not any(0x0E00<=ord(ch)<=0x0E7F for ch in s)
    f=font(n,bold,latin)
    while d.textlength(s,font=f)>940 and n>20:
        n-=1; f=font(n,bold,latin)
    validate_glyphs(s,n,bold,latin)
    if d.textlength(s,font=f)>940:
        raise ValueError("Text exceeds safe width: "+s)
    d.text((W//2,y),s,font=f,fill=color,anchor="mm")
def get_image(out):
    req=urllib.request.Request(IMAGE,headers={"User-Agent":"Mozilla/5.0 EVA media review"})
    with urllib.request.urlopen(req,timeout=35) as resp:
        data=resp.read(10_000_001)
    if len(data)>10_000_000: raise ValueError("Image exceeds limit")
    im=Image.open(io.BytesIO(data)); im.load()
    if im.size!=(512,480): raise ValueError("Source dimensions changed; review required")
    (out/"source.json").write_text(json.dumps({"page":SOURCE,"image":IMAGE,"sha256":hashlib.sha256(data).hexdigest(),"credit":"Cosbydaf","rights":"Original screenshot excerpt for visual commentary; publication rights not verified"},indent=2))
    return im.convert("RGB")
def still(scene,art,path,credit=False):
    im=Image.new("RGB",(W,H),"#0b0b0e");d=ImageDraw.Draw(im)
    d.rectangle((64,64,1016,1856),outline="#30272a",width=2)
    text(d,144,"EVA  /  HORROR ARCHIVE",29,"#a99da0",latin=True)
    d.line((105,218,975,218),fill="#734247",width=3)
    if credit:
        text(d,480,"NES GODZILLA",66,bold=True,latin=True)
        text(d,575,"CREEPYPASTA",34,"#b96b70",latin=True)
        for y,s in [(810,"Original story & artwork"),(1000,"Thai commentary & production"),(1190,"Voice and video system")]:
            text(d,y,s,33,"#a99da0",latin=True)
        text(d,880,"Cosbydaf",58,bold=True,latin=True)
        text(d,1070,"ICE x EVA",52,latin=True)
        text(d,1260,"EVA Video Engine / Thai Som",34,latin=True)
        text(d,1450,"allone-works.com/ngc/",34,latin=True)
        text(d,1590,"Unofficial fan commentary",31,"#a99da0",latin=True)
        text(d,1650,"Godzilla belongs to TOHO",30,"#a99da0",latin=True)
    else:
        text(d,306,scene["label"],32,"#bd686c",latin=True)
        text(d,440,scene["heading"],72,bold=True)
        if scene["art"]:
            # Preserve native aspect ratio. No fake glitches or AI-generated art.
            a=art.resize((960,900),Image.Resampling.NEAREST)
            im.paste(a,(60,525))
            text(d,1475,"ORIGINAL SCREENSHOT / COSBYDAF",24,"#a99da0",latin=True)
        else:
            text(d,950,"C R E E P Y P A S T A",40,"#9a555c",latin=True)
            d.line((245,1030,835,1030),fill="#66363d",width=2)
        for k,line in enumerate(scene["lines"]): text(d,1590+k*78,line,51)
    text(d,1800,"UNOFFICIAL  /  FICTION",25,"#8a777a",latin=True)
    im.save(path)
def render(output):
    output.mkdir(parents=True,exist_ok=True)
    diag=output/"diagnostics";diag.mkdir(exist_ok=True)
    qa=OpeningVoiceQA(output,SR)
    try:
        if not features.check("raqm"): raise RuntimeError("Thai shaping unavailable")
        art=get_image(output)
        # Preflight all rendered text and credits BEFORE costly speech generation.
        # Reuse those exact frames for the final video.
        for i in range(len(SCENES)+1):
            png=diag/f"scene-{i:02}.png"
            still(SCENES[i] if i<len(SCENES) else None,art,png,i==len(SCENES))
            if i==0: Image.open(png).save(output/"preview.png")
        print("Visual preflight passed: all scene and credit glyphs validated",flush=True)
        clips=[]
        for i,s in enumerate(SCENES):
            for attempt in range(3):
                parts=[]
                for j,phrase in enumerate(speech_parts(s["speech"],attempt)):
                    p=diag/f"voice-{i:02}-{attempt}-{j:02}.wav"
                    synthesize(phrase,"thai_som",p)
                    audio=decode(p)
                    if len(audio)>SR*25: raise ValueError("Unexpected speech length")
                    if j: parts.append(np.zeros(round(.20*SR),dtype=np.float32))
                    parts.append(audio)
                a=np.concatenate(parts)
                sf.write(diag/f"voice-{i:02}-{attempt}-joined.wav",a,SR,subtype="PCM_16")
                if qa.check(a,s["speech"],f"source-{i+1}-attempt-{attempt+1}"): break
            else: raise RuntimeError(f"Scene {i+1} failed source QA")
            clips.append(a)
        # Narration-first sample-aligned timeline; generous last hold and credits.
        lead=int(.65*SR);tail=int(1.35*SR)
        counts=[math.ceil((lead+len(a)+tail)*FPS/SR) for a in clips]
        credit_count=8*FPS
        counts.append(credit_count)
        total=sum(counts)/FPS
        ref=np.zeros(sum(counts)*SR//FPS,dtype=np.float32);windows=[];at=0
        for a,count in zip(clips,counts):
            start=at+lead;end=start+len(a);ref[start:end]=a
            windows.append((start/SR,end/SR));at+=count*SR//FPS
        t=np.arange(len(ref),dtype=np.float64)/SR
        # Original synthesized ambience, no borrowed soundtrack.
        bed=(.024*np.sin(2*np.pi*47*t)+.011*np.sin(2*np.pi*71*t+np.sin(.37*t)))*np.minimum(1,t/2)*np.minimum(1,(total-t)/2)
        mixed=mix_aligned(ref,bed,SR)
        sf.write(diag/"narration.wav",ref,SR,subtype="PCM_16");sf.write(diag/"mix.wav",mixed,SR,subtype="PCM_16")
        parts=[]
        for i,count in enumerate(counts):
            png=diag/f"scene-{i:02}.png";mp4=diag/f"scene-{i:02}.mp4"
            run("ffmpeg","-hide_banner","-loglevel","error","-y","-loop","1","-framerate",FPS,"-i",png,
                "-vf",f"fade=t=in:s=0:n=10,fade=t=out:s={count-10}:n=10","-frames:v",count,"-an","-c:v","libx264","-preset","veryfast","-crf","19","-pix_fmt","yuv420p",mp4)
            parts.append(mp4)
        (diag/"concat.txt").write_text("".join(f"file '{p.name}'\n" for p in parts))
        run("ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",diag/"concat.txt","-i",diag/"mix.wav",
            "-c:v","copy","-c:a","aac","-b:a","192k","-ar","48000","-movflags","+faststart","-t",f"{total:.6f}",output/"nes-godzilla-opening.mp4")
        video=output/"nes-godzilla-opening.mp4"
        info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(video)]))
        qa.verify_video(video,info,total,windows,[s["speech"] for s in SCENES],ref)
        (output/"render-info.json").write_text(json.dumps({"scope":"opening commentary only","voice":"thai_som","resolution":[W,H],"fps":FPS,"duration":total,"windows":windows,"qa":"passed","source":SOURCE},ensure_ascii=False,indent=2))
    except Exception as e:
        qa.fail(str(e))
        (output/"nes-godzilla-opening.mp4").unlink(missing_ok=True)
        raise
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",default="output/nes-godzilla");a=p.parse_args();render(Path(a.output))
