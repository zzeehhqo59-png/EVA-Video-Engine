"""Generate a narrated vertical motion-graphics video on GitHub Actions."""
import argparse, json, math, os, shutil, subprocess, tempfile, wave
from verify_audio import VoiceQA
from audio_integrity import mix_aligned
from voice_registry import synthesize
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

W,H,FPS=720,1280,30
SR=24000
BG='#101f1b'; INK='#e9edcf'; SUB='#9db5a2'; LIME='#d4f36a'; GREEN='#76a76a'; DEEP='#355c46'; LINE='#294037'
F='/usr/share/fonts/truetype/noto/NotoSansThai-Bold.ttf'
R='/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf'
LAT='/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
SCENES=[
 ('คุณรู้หรือไม่',['จระเข้แม่น้ำไนล์'],'01 / THE DISCOVERY','คุณรู้หรือไม่ จระเข้แม่น้ำไนล์'),
 ('ตัวโต > ตัวเล็ก',['ตัวโตมันจะตัวโต','กว่าตัวเล็ก'],'02 / SIZE COMPARISON','ตัวโตมันจะตัวโตกว่าตัวเล็ก'),
 ('ตัวเล็ก < ตัวโต',['ส่วนตัวเล็กนั้นมันจะ','เล็กกว่าตัวโต'],'03 / REVERSE ANALYSIS','ส่วนตัวเล็กนั้น มันจะเล็กกว่าตัวโต'),
 ('การเติบโต',['และเมื่อไหร่ที่ตัวเล็กมันโตขึ้น','มันก็จะตัวโตเท่ากับตัวโตเอง'],'04 / GROWTH THEORY','และเมื่อไหร่ที่ตัวเล็กมันโตขึ้น มันก็จะตัวโตเท่ากับตัวโตเอง'),
 ('แชร์ความรู้!',['อย่าลืมแชร์คลิปนี้กับเพื่อนของคุณ','เพื่อที่เขาจะไม่พลาดความรู้ใหม่ๆ'],'05 / PUBLIC SERVICE','อย่าลืมแชร์คลิปนี้กับเพื่อนของคุณ เพื่อที่เขาจะไม่พลาดความรู้ใหม่ ใหม่'),
]
def run(*args,**kw):
    return subprocess.run(list(map(str,args)),check=True,**kw)
def wavwrite(path,a,sr=SR):
    with wave.open(str(path),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(sr)
        w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())
def read_audio(path):
    b=subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-ac','1','-ar',str(SR),'-f','f32le','-'])
    a=np.frombuffer(b,dtype='<f4').copy()
    if len(a)<SR/4 or not np.isfinite(a).all() or np.max(np.abs(a))<.005:
        raise ValueError('Invalid or silent audio: '+str(path))
    return a
def voice_clips(tmp,voice,qa):
    if voice != 'thai_som':
        raise ValueError('This workflow is locked to the requested Thai Som voice')
    out=[]
    split={
        0:['คุณรู้หรือไม่ จระเข้แม่น้ำไนล์'],
        1:['ตัวโตมันจะตัวโตกว่าตัวเล็ก'],
        2:['ส่วนตัวเล็กนั้น มันจะเล็กกว่าตัวโต'],
        3:['และเมื่อไหร่ที่ตัวเล็กมันโตขึ้น','มันก็จะตัวโตเท่ากับตัวโตเอง'],
        4:['อย่าลืมแชร์คลิปนี้กับเพื่อนของคุณ','เพื่อที่เขาจะไม่พลาดความรู้ใหม่ ใหม่'],
    }
    for i,(_,_,_,phrase) in enumerate(SCENES):
        # ASR gets complete scene context rather than isolated short phrases.
        for attempt in range(3):
            chunks=[phrase] if attempt<2 else split[i]
            parts=[]
            for j,chunk in enumerate(chunks):
                p=tmp/f'som-{i}-{j}-{attempt}.wav'
                synthesize(chunk,voice,p)
                a=read_audio(p)
                if len(a)>SR*20:
                    raise ValueError('Unexpectedly long speech')
                parts.append(a)
                if j<len(chunks)-1:
                    parts.append(np.zeros(int(.16*SR),dtype=np.float32))
            audio=np.concatenate(parts)
            if qa.check(audio,phrase,f'source-scene-{i+1}-try{attempt+1}'):
                out.append(audio)
                break
        else:
            reason=f'TTS failed scene verification for scene {i+1} after three attempts'
            qa.fail(reason)
            raise RuntimeError(reason)
    return voice,out
@lru_cache(None)
def font(n,k='b'):
    return ImageFont.truetype({'b':F,'r':R,'m':LAT}[k],n)
def ease(x):
    return 1-(1-max(0,min(1,x)))**3
def text(d,x,y,s,n=40,c=INK,k='b',anchor='mm'):
    d.text((x,y),s,font=font(n,k),fill=c,anchor=anchor)
def rr(d,xy,r,fill=None,outline=None,width=1):
    d.rounded_rectangle(tuple(map(int,xy)),r,fill=fill,outline=outline,width=width)
def croc(d,x,y,s):
    if s<.015:return
    def pt(a,b):return (x+a*s,y+b*s)
    def shape(points,c):d.polygon([pt(a,b) for a,b in points],fill=c)
    def ell(a,b,c,e,col):d.ellipse((*pt(a,b),*pt(c,e)),fill=col)
    shape([(-207,12),(-154,-8),(-106,-23),(-78,-36),(-20,-47),(41,-40),(85,-23),(111,-8),(163,-11),(211,-2),(211,19),(161,33),(98,32),(58,43),(-35,46),(-91,34),(-145,22)],GREEN)
    shape([(-207,12),(-140,18),(-85,23),(-23,25),(55,25),(99,18),(211,19),(161,33),(98,32),(58,43),(-35,46),(-91,34),(-145,22)],'#a8c77e')
    for a,b in [(-99,-26),(-73,-36),(-43,-44),(-10,-46),(22,-43),(54,-34)]:shape([(a-9,b+4),(a,b-13),(a+12,b+5)],DEEP)
    for a in [-57,44]:
        shape([(a-18,27),(a+10,31),(a+18,58),(a+38,62),(a+37,70),(a+3,70),(a-12,52)],DEEP)
        shape([(a-8,25),(a+13,32),(a+6,52),(a-10,56),(a-8,63),(a-37,63),(a-28,51)],GREEN)
    ell(72,-30,103,2,GREEN);ell(81,-22,96,-6,LIME);ell(87,-20,91,-7,BG);ell(190,0,198,5,DEEP)
    d.line([pt(112,16),pt(162,19),pt(210,13)],fill=DEEP,width=max(1,int(2*s)))
    for a in [129,148,169,190]:shape([(a,18),(a+5,25),(a+10,18)],INK)
    for a,b in [(-60,-12),(-24,-17),(10,-10),(43,-4),(-39,9),(0,6)]:ell(a,b,a+9,b+5,DEEP)
def measure(d,x1,x2,y):
    d.line((x1,y,x2,y),fill=SUB,width=2)
    for x in [x1,x2]:d.line((x,y-8,x,y+8),fill=SUB,width=2)
    for i in range(1,8):
        x=x1+(x2-x1)*i/8;d.line((x,y-4,x,y+4),fill=LINE,width=2)
def background():
    im=Image.new('RGB',(W,H),BG);d=ImageDraw.Draw(im)
    for x in range(0,W,40):d.line((x,165,x,1020),fill='#172b24')
    for y in range(165,1020,40):d.line((0,y,W,y),fill='#172b24')
    for y in [111,1165]:d.line((42,y,678,y),fill=LINE,width=2)
    text(d,42,59,'NILE / FIELD NOTES',17,SUB,'m','lm');text(d,678,59,'VOL. 01',17,SUB,'m','rm')
    text(d,42,1209,'SCIENCE / TECHNICALLY',16,SUB,'m','lm');text(d,678,1209,'CROC LAB',16,SUB,'m','rm')
    return im
def frame(base,k,u,dur,t,total):
    head,subs,eyebrow,_=SCENES[k]; e=ease(u/.55)
    im=base.copy();d=ImageDraw.Draw(im)
    rr(d,(42,132,678,138),3,LINE);rr(d,(42,132,42+636*t/total,138),3,LIME)
    text(d,42,183,eyebrow,17,LIME,'m','lm')
    text(d,360,257+22*(1-e),head,52 if k else 62)
    if k==0:
        for r in (140,190,240):d.ellipse((360-r,590-r,360+r,590+r),outline=LINE,width=2)
        angle=t*.55;d.line((360,590,360+238*math.cos(angle),590+238*math.sin(angle)),fill=DEEP,width=2)
        croc(d,360,580,1.27*ease(u/.85));text(d,360,850,'CROCODYLUS NILOTICUS',19,SUB,'m');text(d,360,902,'ข้อมูลที่อาจเปลี่ยนชีวิตคุณ',28,LIME)
    elif k in (1,2):
        for j,(y,s) in enumerate(zip([455,740],[1.20,.55])):
            selected=j==k-1
            rr(d,(42,y-112,678,y+132),18,'#20372d' if selected else '#14251f',LIME if selected else LINE,2)
            text(d,65,y-79,'ตัวโต' if j==0 else 'ตัวเล็ก',28,LIME if selected else SUB,'b','lm')
            croc(d,360,y+1,s*ease((u-j*.14)/.65));measure(d,360-211*s,360+211*s,y+96)
        text(d,360,910,'ผลการวิเคราะห์: ชัดเจนมาก',27,LIME)
    elif k==3:
        rr(d,(42,341,678,581),18,'#20372d',LINE,2);text(d,65,378,'ตัวโต',28,SUB,'b','lm');croc(d,360,455,1.20);measure(d,107,613,547)
        rr(d,(42,620,678,865),18,'#20372d',LIME,2);text(d,65,659,'ตัวเล็ก → ตัวโต',28,LIME,'b','lm')
        growth=ease((u-.4)/max(.6,dur*.7-.4));s=.55+.65*growth
        croc(d,360,731,s);measure(d,360-211*s,360+211*s,828)
        rr(d,(85,912,635,928),8,LINE);rr(d,(85,912,85+550*growth,928),8,LIME)
        text(d,360,968,'ขนาดเท่ากัน!' if growth>.99 else 'กำลังเติบโต...',30,LIME)
    else:
        for j in range(3):
            r=155+j*50+8*math.sin(u*2+j);d.ellipse((360-r,590-r,360+r,590+r),outline=LINE,width=2)
        pos=[(246,590),(449,476),(449,704)];d.line([pos[0],pos[1]],fill=LIME,width=12);d.line([pos[0],pos[2]],fill=LIME,width=12)
        for j,(x,y) in enumerate(pos):
            r=30+5*math.sin(u*3+j);d.ellipse((x-r,y-r,x+r,y+r),fill=LIME)
        croc(d,360,857,.62);text(d,360,944,'ส่งต่อสิ่งที่คุณเพิ่งค้นพบ',29,LIME)
    rr(d,(35,1026,685,1145),16,INK)
    for j,line in enumerate(subs):
        sz=36
        while d.textlength(line,font=font(sz))>610:sz-=1
        text(d,360,1085+(j-(len(subs)-1)/2)*43,line,sz,BG)
    return im
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--voice',default='thai_som');ap.add_argument('--output',default='output');args=ap.parse_args()
    output=Path(args.output);output.mkdir(parents=True,exist_ok=True)
    if not features.check_feature('raqm'):raise RuntimeError('Pillow must support Thai text shaping (RAQM)')
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder);qa=VoiceQA(output,SR);engine,clips=voice_clips(tmp,args.voice,qa)
        # Each scene lasts exactly as long as its narration plus natural pauses.
        counts=[math.ceil((len(a)/SR+.75)*FPS) for a in clips]
        counts[-1]+=math.ceil(1.25*FPS)
        n=sum(counts)*SR//FPS
        voice=np.zeros(n,dtype=np.float64);music=np.zeros(n,dtype=np.float64)
        at=0;starts=[];speech_windows=[]
        for a,c in zip(clips,counts):
            starts.append(at/SR);start=at+int(.12*SR)
            voice[start:start+len(a)]=a
            speech_windows.append((start/SR,(start+len(a))/SR))
            at+=c*SR//FPS
        wavwrite(tmp/'voice.wav',voice)
        diagnostic=output/'diagnostics';diagnostic.mkdir(exist_ok=True)
        wavwrite(diagnostic/'narration.wav',voice)
        (diagnostic/'timeline.json').write_text(json.dumps({'sample_rate':SR,'fps':FPS,'frame_counts':counts,'speech_windows_seconds':speech_windows,'total_samples':n},indent=2),encoding='utf8')
        def tone(at,dur,hz,amp,decay):
            a=int(at*SR);m=min(int(dur*SR),n-a)
            if m<=0:return
            x=np.arange(m)/SR
            music[a:a+m]+=amp*np.minimum(x/.012,1)*np.exp(-decay*x)*(np.sin(2*np.pi*hz*x)+.17*np.sin(4*np.pi*hz*x))
        for j,at in enumerate(np.arange(0,n/SR,.5)):
            tone(at,.34,[110,110,130.81,98][(j//4)%4],.06,10)
            if j%2==0:tone(at+.26,.18,[440,523.25,659.25,587.33][(j//2)%4],.018,15)
        for at in starts:
            for j,f in enumerate([440,554.37,659.25]):tone(at+j*.075,.4,f,.028,10)
        music*=np.minimum(np.arange(n)/SR/.3,1)*np.minimum((n-np.arange(n))/SR/.5,1)
        wavwrite(tmp/'music.wav',music)
        # Mix without time-shifting filters; sample count is unchanged.
        mixed=mix_aligned(voice,music,SR)
        wavwrite(diagnostic/'mixed-24k.wav',mixed)
        run('ffmpeg','-y','-v','error','-i',diagnostic/'mixed-24k.wav','-ar','48000',diagnostic/'mixed-48k.wav')
        total=sum(counts)/FPS;base=background()
        p=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(diagnostic/'mixed-48k.wav'),'-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart','-t',f'{total:.6f}',str(output/'nile-narrated.mp4')],stdin=subprocess.PIPE)
        try:
            idx=0
            for k,count in enumerate(counts):
                for i in range(count):
                    im=frame(base,k,i/FPS,count/FPS,idx/FPS,total)
                    if idx==min(30,counts[0]-1):im.save(output/'preview.png')
                    p.stdin.write(im.tobytes());idx+=1
                print(f'Rendered scene {k+1}/{len(counts)}',flush=True)
            p.stdin.close()
            if p.wait()!=0:raise RuntimeError('FFmpeg failed')
        finally:
            if p.poll() is None:p.kill();p.wait()
        info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(output/'nile-narrated.mp4')]))
        assert {s['codec_type'] for s in info['streams']} >= {'audio','video'}
        qa.verify_video(output/'nile-narrated.mp4',info,total,speech_windows,[s[3] for s in SCENES],voice)
        
        meta={'engine':engine,'duration_seconds':float(info['format']['duration']),'scene_start_seconds':starts,'scene_duration_seconds':[c/FPS for c in counts],'resolution':[W,H],'fps':FPS,'spoken_script':[s[3] for s in SCENES],'speech_windows_seconds':speech_windows,'qa_status':'passed'}
        (output/'render-info.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
        print(json.dumps(meta,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
