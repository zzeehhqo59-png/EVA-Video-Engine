"""Procedural lighting and authored VFX. No assets, TTS, physics or random state.
Effect timing is resolved from audio-first line boundaries; never grants abilities.
"""
import math,random
from dataclasses import dataclass
from functools import lru_cache
from PIL import Image,ImageDraw,ImageChops,ImageFilter
from camera import Camera

KINDS={"fire","water","wind","lightning","burst","aura","slash","dust"}
COLORS={"fire":(255,137,65),"water":(88,186,232),"wind":(190,230,218),
        "lightning":(158,188,255),"burst":(255,189,91),"aura":(246,211,111),
        "slash":(205,244,234),"dust":(179,154,115)}
AMBIENT={"day":(1.,.98,.94),"dawn":(1.,.88,.78),"dusk":(.91,.77,.82),"night":(.58,.69,.85)}
def clamp(v,lo=0.,hi=1.):return max(lo,min(hi,v))
def rgba(color,a):return (*color,round(clamp(a)*255))
@dataclass(frozen=True)
class Effect:
    id:str
    kind:str
    actor:str
    start:int
    end:int
    strength:float
    shake:float
    seed:int
@dataclass(frozen=True)
class Pulse:
    kind:str
    x:float
    y:float
    u:float
    strength:float
    seed:int
    shake:float=0.
    blade:tuple|None=None
    @property
    def color(self):return COLORS[self.kind]
    @property
    def energy(self):
        return self.strength*min(1.,self.u*8,max(0.,(1-self.u)*3))

class Effects:
    def __init__(self,raw,lines,starts,actors,fps=24):
        if raw.get("version")!=1 or not isinstance(raw.get("effects"),list):
            raise ValueError("Invalid VFX manifest")
        if len(lines)!=len(starts) or fps<=0:raise ValueError("Invalid VFX timeline")
        byid={l["id"]:(l,s) for l,s in zip(lines,starts)}
        self.events=[];ids=set()
        for item in raw["effects"]:
            if not isinstance(item,dict) or set(item)!={"id","kind","actor","line","anchor","offset","duration","strength","shake","seed"}:raise ValueError("Invalid effect fields")
            id,kind,actor=item["id"],item["kind"],item["actor"]
            if not isinstance(id,str) or not id or id in ids or kind not in KINDS or actor not in actors or item["line"] not in byid or item["anchor"] not in ("start","end"):
                raise ValueError("Invalid effect identity or anchor")
            for key,lo,hi in (("offset",0,2),("duration",.15,8),("strength",.1,1),("shake",0,7)):
                v=item[key]
                if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError("Invalid effect "+key)
            if type(item["seed"]) is not int:raise ValueError("Invalid effect seed")
            line,start=byid[item["line"]]
            base=start if item["anchor"]=="start" else line["end_frame"]
            f=base+round(item["offset"]*fps)
            self.events.append(Effect(id,kind,actor,f,f+max(1,round(item["duration"]*fps)),float(item["strength"]),float(item["shake"]),item["seed"]))
            ids.add(id)
        self.events.sort(key=lambda e:e.start)
    def at(self,frame,anchors):
        out=[]
        for e in self.events:
            if e.start<=frame<e.end:
                x,y,alt=anchors[e.actor]
                out.append(Pulse(e.kind,x,y-alt-(8 if e.kind=="dust" else 112),(frame-e.start)/(e.end-e.start),e.strength,e.seed,e.shake))
        return out
    def report(self):return [dict(e.__dict__) for e in self.events]

def light_position(env):
    if env is not None and env.kind=="interior":return (240,180)
    return (1015,100 if env is None or env.time=="day" else 190)
def ground_shadow(im,x,y,alt,env,pulses=()):
    lx,ly=light_position(env)
    dx=x-lx;dy=max(120,y-ly);n=math.hypot(dx,dy)
    length=18+min(70,alt*.35)
    cx=x+dx/n*length;cy=y+6+dy/n*length*.26
    radius=54+alt*.10;h=12+alt*.045
    d=ImageDraw.Draw(im,"RGBA")
    opacity=0.18 if env is not None and env.time=="night" else .27
    if env is not None and env.weather in ("mist","rain","snow"):opacity*=.76
    for scale,weight in ((1.45,.18),(1.2,.25),(1.,.5)):
        d.ellipse((cx-radius*scale,cy-h*scale,cx+radius*scale,cy+h*scale),fill=rgba((28,35,43),opacity*weight))

@lru_cache(maxsize=48)
def radial(radius):
    # Small cached radial gradient, not a full-frame blur.
    size=2*radius+1;im=Image.new("L",(size,size));d=ImageDraw.Draw(im)
    for r in range(radius,0,-max(1,radius//24)):
        a=round(255*(1-r/radius)**2)
        d.ellipse((radius-r,radius-r,radius+r,radius+r),fill=a)
    return im.filter(ImageFilter.GaussianBlur(max(1,radius//45)))
def glow(im,x,y,r,color,energy):
    if energy<=0:return
    r=max(8,min(220,round(r)));x,y=round(x),round(y)
    l,t=max(0,x-r),max(0,y-r);rr,b=min(im.width,x+r+1),min(im.height,y+r+1)
    if rr<=l or b<=t:return
    mask=radial(r).crop((l-x+r,t-y+r,rr-x+r,b-y+r)).point(lambda v:round(v*clamp(energy)*.65))
    patch=im.crop((l,t,rr,b));bright=ImageChops.add(patch,Image.new("RGB",patch.size,tuple(round(c*.65) for c in color)))
    im.paste(bright,(l,t),mask)
def shade_cast(layer,env,pulses):
    # Preserve alpha and all world coordinates, including item silhouettes.
    box=layer.getbbox()
    if box is None:return layer
    sub=layer.crop(box);alpha=sub.getchannel("A");rgb=sub.convert("RGB")
    factors=AMBIENT[env.time if env is not None else "day"]
    if env is not None and env.weather in ("rain","mist"):factors=tuple(v*.92 for v in factors)
    table=[round(clamp(i*f,0,255)) for f in factors for i in range(256)]
    rgb=rgb.point(table)
    for p in pulses:
        if p.kind in ("fire","lightning","burst","aura"):
            glow(rgb,p.x-box[0],p.y-box[1],170,p.color,p.energy*.75)
    rgb.putalpha(alpha);out=Image.new("RGBA",layer.size);out.paste(rgb,box[:2]);return out
def camera_reaction(cam,pulses,w=1280,h=720):
    dx=dy=0.
    for p in pulses:
        e=p.shake*p.strength*(1-p.u)**3*min(1,p.u*12)
        dx+=math.sin(p.u*34)*e;dy+=math.cos(p.u*27)*e*.55
    dx=clamp(dx,-7,7);dy=clamp(dy,-4,4)
    if abs(dx)+abs(dy)<.01:return cam
    # Tiny overscan enables shake even in wide shots without exposing edges.
    z=max(cam.zoom,1.024)
    return Camera(cam.x+dx,cam.y+dy,z).bounded(w,h)
def draw_effects(im,pulses,front=False):
    for p in pulses:
        if p.energy<=0:continue
        x,y,u,c=p.x,p.y,p.u,p.color;e=p.energy
        if not front:
            if p.kind in ("fire","lightning","burst","aura"):glow(im,x,y,165,c,e*.55)
            continue
        d=ImageDraw.Draw(im,"RGBA");r=random.Random(p.seed)
        if p.kind=="aura":
            for k in range(3):
                z=45+(u*120+k*29)%110
                d.ellipse((x-z,y-z*.78,x+z,y+z*.78),outline=rgba(c,e*.62),width=2)
        elif p.kind in ("wind","slash") and p.blade:
            # Short translucent crescent tied to the actual rendered blade.
            # Do not draw a generic actor-centered ring across the face.
            a,b=p.blade;dx,dy=b[0]-a[0],b[1]-a[1];n=max(1,math.hypot(dx,dy))
            ux,uy=dx/n,dy/n;nx,ny=-uy,ux
            span=12+32*math.sin(math.pi*u);outer=[];inner=[]
            for k in range(17):
                q=k/16;bulge=math.sin(math.pi*q)
                px=a[0]+dx*q;py=a[1]+dy*q
                outer.append((px+nx*span*bulge,py+ny*span*bulge))
                inner.append((px+nx*span*.22*bulge,py+ny*span*.22*bulge))
            d.polygon(outer+inner[::-1],fill=rgba(c,e*.46))
            d.line(outer,fill=rgba((238,255,250),e*.88),width=2)
            # A small localized glint at the blade tip; no screen-wide bloom.
            tx,ty=b;r0=3+4*e
            d.line((tx-r0,ty,tx+r0,ty),fill=rgba((250,255,247),e),width=2)
            d.line((tx,ty-r0,tx,ty+r0),fill=rgba((250,255,247),e),width=2)
            continue
        elif p.kind in ("wind","slash","water"):
            for k in range(4):
                z=30+u*110+k*17;yy=y+(k-1.5)*14
                d.arc((x-z,yy-z*.44,x+z,yy+z*.44),190+25*k,340+20*k,fill=rgba(c,e*.85),width=3 if p.kind=="slash" else 2)
        elif p.kind=="lightning":
            pts=[(x,y-110)]
            for k in range(1,7):
                pts.append((x+r.uniform(-32,32)+math.sin(u*9+k)*9,y-110+k*25))
            d.line(pts,fill=rgba(c,e*.9),width=7,joint="curve")
            d.line(pts,fill=rgba((239,245,255),e),width=2,joint="curve")
        elif p.kind=="burst":
            z=15+u*145;d.ellipse((x-z,y-z*.62,x+z,y+z*.62),outline=rgba(c,e*.7),width=3)
        for k in range(22 if p.kind=="burst" else 15):
            a=r.random()*math.tau;speed=r.uniform(35,125);size=r.uniform(1.5,5)
            if p.kind=="fire":
                px=x+math.cos(a)*speed*.40*(1-u);py=y-speed*u*1.7;size*=1.6
            elif p.kind=="dust":
                px=x+math.cos(a)*speed*u;py=y-abs(math.sin(a))*speed*u*.35;size*=2.4
            else:
                px=x+math.cos(a)*speed*u;py=y+math.sin(a)*speed*u*.72
            rr=max(1,size*(1-u*.65));d.ellipse((px-rr,py-rr,px+rr,py+rr),fill=rgba(c,e*.72))
