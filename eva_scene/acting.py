"""Reusable deterministic acting layer. No TTS or genre dependencies."""
import math, hashlib
from PIL import ImageColor
from dataclasses import dataclass
# eye height, outer brow, inner brow, smile, lip width, blush
EMOTIONS={
 "neutral":(1,0,0,0,1,0), "happy":(.78,2,2,1,1.15,.7),
 "angry":(.65,4,-5,-.65,.95,.2), "sad":(.8,-3,5,-1,.85,.1),
 "surprised":(1.25,6,6,0,.72,.2), "worried":(1.05,-1,5,-.75,.9,.25),
 "confused":(.9,2,1,-.25,.85,.15), "determined":(.72,3,-2,.35,1,.1),
 "embarrassed":(.72,0,4,-.15,.9,1), "relieved":(.68,1,2,.8,1,.4),
 "tired":(.52,-2,0,-.2,.9,0), "curious":(1.12,3,4,.2,1,.15),
}
GESTURES={"none","explain","plead","shrug","salute","think","celebrate"}
GAZE={"partner":3,"away":-3,"front":0}
DEFAULT=("neutral","none","partner")
def smooth(u):
    u=max(0.,min(1.,u));return u*u*(3-2*u)
def validate(raw,lines,actors):
    if raw.get("version")!=1 or not isinstance(raw.get("lines"),dict):raise ValueError("Invalid acting manifest")
    ids={l["id"] for l in lines};out={}
    for lid,entries in raw["lines"].items():
        if lid not in ids or not isinstance(entries,dict):raise ValueError("Unknown acting line "+lid)
        out[lid]={}
        for actor,cue in entries.items():
            if actor not in actors or not isinstance(cue,list) or len(cue)!=3:raise ValueError("Invalid cue")
            e,g,z=cue
            if e not in EMOTIONS or g not in GESTURES or z not in GAZE:raise ValueError("Invalid acting values")
            out[lid][actor]=tuple(cue)
    return out
def blink(frame,actor):
    seed=int.from_bytes(hashlib.sha256(actor.encode()).digest()[:2],"big")
    period=83+seed%39;phase=(frame+seed%period)%period
    return (.55,0.,.55)[phase] if phase<3 else 1.
def mouth_level(voice,frame,sr,fps=24):
    at=round(frame*sr/fps);half=max(1,sr//48)
    chunk=voice[max(0,at-half):min(len(voice),at+half)]
    if not len(chunk):return 0
    rms=math.sqrt(sum(float(x)**2 for x in chunk)/len(chunk))
    return 0 if rms<.009 else 1 if rms<.035 else 2 if rms<.085 else 3
@dataclass(frozen=True)
class Performance:
    expression:tuple
    gaze:int
    eyelid:float
    mouth:int
    gesture:str
    tick:int
def performance(cues,actor,lines,starts,ends,index,frame,voice,sr,fps=24):
    old=DEFAULT
    for line in lines[:index]:
        old=cues.get(line["id"],{}).get(actor,old)
    line=lines[index]
    current=cues.get(line["id"],{}).get(actor,(old[0],"none",old[2]))
    age=max(0,frame-starts[index]);duration=max(1,ends[index]-starts[index])
    u=round(smooth(age/6)*4)/4
    expr=tuple(round(a+(b-a)*u,2) for a,b in zip(EMOTIONS[old[0]],EMOTIONS[current[0]]))
    gaze=round(GAZE[old[2]]+(GAZE[current[2]]-GAZE[old[2]])*u)
    talking=line["character"]==actor and starts[index]<=frame<line["end_frame"]
    active=max(1,min(duration-1,round(1.4*fps)))
    tick=round(24*min(1,age/active))
    return Performance(expr,gaze,blink(frame,actor),mouth_level(voice,frame,sr,fps) if talking else 0,current[1],tick)
def draw_face(d,role,expr,gaze,eyelid,mouth,ink,iris=None,skin="#f4cfaa"):
    eye,outer,inner,smile,width,blush=expr
    for i,x in enumerate((99,153)):
        left,right=(outer,inner) if i==0 else (inner,outer)
        d.line((x-11,105-left,x+11,105-right),fill=ink,width=3)
        h=14*eye*eyelid
        if h<1:d.arc((x-11,120,x+11,132),0,180,fill=ink,width=3)
        else:
            d.ellipse((x-12,126-h,x+12,126+h),fill="#fff3de",outline=ink,width=2)
            ph=max(1,h-3);cx=x+gaze
            d.ellipse((cx-6,126-ph,cx+6,126+ph),fill=iris or ("#35566b" if role=="hero" else "#75465f"))
            if h>6:d.ellipse((cx-3,126-ph+2,cx+1,126-ph+6),fill="white")
        if blush>.05:
            color=tuple(round(a+(b-a)*blush) for a,b in zip(ImageColor.getrgb(skin),(225,139,139)))
            d.ellipse((x-12,146,x+12,152),fill=color)
    x,y=125,157;w=9*width
    if mouth:
        h=(0,3,6,9)[min(3,int(mouth))]
        d.ellipse((x-w,y-h,x+w,y+h),fill="#80494c",outline=ink,width=2)
        if h>=6:d.rounded_rectangle((x-w*.6,y+h*.15,x+w*.6,y+h*.72),radius=2,fill="#d58c8b")
    elif abs(smile)>.12:
        d.line([(x-w,y-smile*3),(x-w*.5,y+smile*2),(x,y+smile*3),(x+w*.5,y+smile*2),(x+w,y-smile*3)],fill=ink,width=2,joint="curve")
    else:d.line((x-w*.7,y,x+w*.7,y),fill=ink,width=2)
