"""Deterministic 2D cinematic camera; world coordinates never mutate.
Cues are anchored to dialogue IDs, then resolved to actual audio-first frames.
Camera operates on a completed world layer before screen-space titles/subtitles.
"""
from dataclasses import dataclass
import bisect, math
from PIL import Image

MODES={"wide","two","medium","close","follow","detail"}
MOVES={"cut","glide"}
def clamp(x,lo,hi):return max(lo,min(hi,x))
def ease(u):
    u=clamp(u,0.,1.);return u*u*(3-2*u)
@dataclass(frozen=True)
class Camera:
    x:float
    y:float
    zoom:float
    def bounded(self,width,height):
        if not all(math.isfinite(v) for v in (self.x,self.y,self.zoom)) or self.zoom<1:
            raise ValueError("Invalid camera")
        z=min(2.6,self.zoom);hw=width/(2*z);hh=height/(2*z)
        return Camera(clamp(self.x,hw,width-hw),clamp(self.y,hh,height-hh),z)
    def box(self,width,height):
        c=self.bounded(width,height);hw=width/(2*c.zoom);hh=height/(2*c.zoom)
        return (c.x-hw,c.y-hh,c.x+hw,c.y+hh)
    def project(self,p,width,height):
        c=self.bounded(width,height)
        return ((p[0]-c.x)*c.zoom+width/2,(p[1]-c.y)*c.zoom+height/2)
def mix(a,b,u):
    return Camera(a.x+(b.x-a.x)*u,a.y+(b.y-a.y)*u,a.zoom+(b.zoom-a.zoom)*u)
@dataclass(frozen=True)
class Shot:
    frame:int
    line:str
    mode:str
    target:str
    move:str
    ease_frames:int
    push:float
class Director:
    def __init__(self,raw,lines,starts,actors,width=1280,height=720,fps=24):
        if raw.get("version")!=1 or not isinstance(raw.get("shots"),list):
            raise ValueError("Invalid camera manifest")
        if not lines or len(lines)!=len(starts) or any(type(f) is not int or f<0 for f in starts) or any(b<=a for a,b in zip(starts,starts[1:])):
            raise ValueError("Invalid camera timeline")
        if width<=0 or height<=0 or fps<=0:raise ValueError("Invalid frame dimensions")
        self.width,self.height,self.fps=width,height,fps
        ids={l["id"]:f for l,f in zip(lines,starts)}
        if len(ids)!=len(lines):raise ValueError("Duplicate dialogue ID")
        self.shots=[Shot(0,"intro","wide","all","cut",0,0.)]
        last=-1
        for cue in raw["shots"]:
            line=cue.get("line");mode=cue.get("mode");target=cue.get("target","all")
            move=cue.get("move","cut");seconds=cue.get("seconds",.65);push=cue.get("push",0.)
            if line not in ids or mode not in MODES or move not in MOVES:raise ValueError("Invalid shot cue")
            if mode in {"wide","two"}:
                if target!="all":raise ValueError("Wide/two shot targets all")
            elif target not in actors:raise ValueError("Unknown camera target")
            if type(seconds) not in (int,float) or not math.isfinite(seconds) or not .1<=seconds<=2:
                raise ValueError("Invalid camera movement duration")
            if type(push) not in (int,float) or not math.isfinite(push) or not -.25<=push<=.35:
                raise ValueError("Invalid zoom drift")
            frame=ids[line]
            if frame<=last:raise ValueError("Shots must follow dialogue order")
            last=frame
            shot=Shot(frame,line,mode,target,move,round(seconds*fps) if move=="glide" else 0,float(push))
            if frame==0:self.shots[0]=shot
            else:self.shots.append(shot)
        self.frames=[s.frame for s in self.shots]
    def select(self,frame):
        return max(0,bisect.bisect_right(self.frames,frame)-1)
    def _camera(self,shot,views,age):
        w,h=self.width,self.height
        people=list(views.values())
        if not people:raise ValueError("Camera needs actor anchors")
        if shot.mode=="wide":
            cam=Camera(w/2,h/2,1.)
        elif shot.mode=="two":
            left=min(v[0] for v in people)-135;right=max(v[0] for v in people)+135
            top=min(v[1]-290-v[2] for v in people);bottom=max(v[1]+22 for v in people)
            z=max(1.,min(1.42,w/(right-left),h/(bottom-top+90)))
            cam=Camera((left+right)/2,(top+bottom)/2,z)
        else:
            if shot.target not in views:raise ValueError("Missing camera actor "+shot.target)
            x,y,alt=views[shot.target]
            z,offset={"medium":(1.70,130),"close":(2.30,180),"follow":(1.37,135),"detail":(2.15,65)}[shot.mode]
            cam=Camera(x,y-alt-offset,z)
        # Slow, bounded push-in; not a frame-dependent random shake.
        drift=shot.push*ease(age/max(1,3*self.fps))
        # Never sacrifice two-shot framing for zoom drift.
        if shot.mode in {"wide","two"}:drift=0.
        return Camera(cam.x,cam.y,max(1.,cam.zoom+drift)).bounded(w,h)
    def camera(self,frame,views):
        i=self.select(frame);s=self.shots[i];age=max(0,frame-s.frame)
        dest=self._camera(s,views,age)
        if i and s.move=="glide" and age<s.ease_frames:
            prev=self.shots[i-1]
            origin=self._camera(prev,views,max(0,s.frame-prev.frame))
            return mix(origin,dest,ease(age/s.ease_frames)).bounded(self.width,self.height)
        return dest
    def report(self):
        return [{"frame":s.frame,"line":s.line,"mode":s.mode,"target":s.target,
                 "move":s.move,"ease_frames":s.ease_frames,"push":s.push} for s in self.shots]
def apply_camera(image,cam):
    """Crop a floating-point viewport without changing aspect ratio or frame size."""
    w,h=image.size
    if cam.zoom==1:return image.copy()
    return image.resize((w,h),Image.Resampling.BICUBIC,box=cam.box(w,h))
