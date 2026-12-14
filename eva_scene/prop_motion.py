"""Visual adapter from validated Story snapshots to the existing 2D rig.
No voice models or external images. Palm anchors are shared by limbs and props.
"""
import math, sys
from pathlib import Path
from dataclasses import dataclass,replace
from PIL import ImageDraw
from arm_rig import CANVAS,arm_joints,reach_joints
from walk_rig import REST
from character_builder import profile
# Resolve the sibling core module independently of renderer import order.
CORE = str(Path(__file__).resolve().parents[1] / "eva_core")
if CORE not in sys.path: sys.path.insert(0, CORE)
from continuity import Actor,Prop,Event,Location,Story,smooth

INK="#303744"
GOLD="#dfb775"
SLOTS={"waist_left":(215,254),"waist_right":(315,254),"back":(312,250),
       "chest":(260,238),"ring":(291,269)}
def clamp(u):return max(0.,min(1.,u))
def lerp(a,b,u):return tuple(x+(y-x)*u for x,y in zip(a,b))
def at(actor,slot):return Location("actor",actor,slot)
def inside(prop):return Location("container",prop)
def unit(v):
    n=math.hypot(*v)
    return (v[0]/n,v[1]/n) if n>1e-8 else (0.,-1.)
def plus(a,b,k=1):return (a[0]+b[0]*k,a[1]+b[1]*k)
def side_of(slot):return -1 if slot=="left_hand" else 1
def is_hand(loc):return loc["kind"]=="actor" and loc["slot"] in ("left_hand","right_hand")

@dataclass(frozen=True)
class View:
    actor:str
    role:str
    x:float
    y:float
    face:int=1
    pose:str="idle"
    tick:int=0
    mouth:bool=False
    blink:bool=False
    speaking:bool=False
    gait:tuple=REST
    altitude:float=0
    expression:tuple=None
    gaze:int=0
    eyelid:float=1.
    mouth_level:int=0
    motion:object=None
    armed:bool=False
    def origin(self):return (round(self.x-CANVAS[0]/2),round(self.y-self.altitude-324))
    def world(self,p):
        if self.motion is not None:
            x,y=self.motion.xy(self.motion.pose.joints["pelvis"],self.y-self.altitude)
            return (x+(p[0]-260)*self.face*.72,y+p[1]-268)
        ox,oy=self.origin()
        return (ox+(CANVAS[0]-1-p[0] if self.face<0 else p[0]),oy+p[1]+self.gait[4])
    def local(self,p):
        if self.motion is not None:
            x,y=self.motion.xy(self.motion.pose.joints["pelvis"],self.y-self.altitude)
            return (260+(p[0]-x)/(self.face*.72),268+p[1]-y)
        ox,oy=self.origin();x=p[0]-ox
        return (CANVAS[0]-1-x if self.face<0 else x,p[1]-oy-self.gait[4])
    def vector(self,v):return (v[0]*self.face,v[1])
    def hand(self,slot):
        if self.motion is not None:
            from motion_adapter import arm
            return arm(self,slot)[-1]
        *_,p,a=arm_joints(side_of(slot),self.pose,self.tick,self.speaking)
        return self.world(p)
    def resolve_hand(self,slot,p):
        if self.motion is not None:
            from motion_adapter import arm
            return arm(self,slot,p)[-1]
        *_,hand,_=reach_joints(side_of(slot),self.local(p))
        return self.world(hand)

def sheath_axis(view):return view.vector((.28,math.sqrt(1-.28**2)))
def sheath_mouth(view,slot):return view.world(SLOTS[slot])
def sheath_grip(view,slot):return plus(sheath_mouth(view,slot),sheath_axis(view),-11)
def hand_axis(view,slot):
    if view.motion is not None:
        from motion_adapter import sword_axis
        return sword_axis(view,slot)
    *_,a=arm_joints(side_of(slot),view.pose,view.tick,view.speaking)
    return view.vector((math.sin(a),-math.cos(a)))

class Layout:
    def __init__(self,snapshot,views):
        self.snapshot=snapshot;self.views={v.actor:v for v in views};self.props=snapshot["props"]
        self.targets={};self.items={};self.transition=snapshot["transition"]
        for id,p in self.props.items():
            self.items[id]=self.rest(p)
        if self.transition and self.transition["prop"]:
            self.animate(self.transition)
    def anchor(self,loc):
        kind=loc["kind"]
        if kind=="actor":
            v=self.views[loc["ref"]]
            return v.hand(loc["slot"]) if is_hand(loc) else v.world(SLOTS[loc["slot"]])
        if kind=="container":
            p=self.props[loc["ref"]]
            return self.anchor(p["location"])
        if kind=="ground":return (loc["x"],loc["y"])
        if kind=="floating":
            v=self.views[loc["ref"]]
            return v.world((362,110))
        raise ValueError("No visual anchor "+kind)
    def rest(self,p):
        loc=p["location"];kind=p["kind"];position=self.anchor(loc);axis=(0.,-1.);visible=1.
        if loc["kind"]=="container":
            c=self.props[loc["ref"]]
            if c["kind"]=="sheath" and kind=="sword":
                l=c["location"];v=self.views[l["ref"]]
                position=sheath_grip(v,l["slot"]);axis=sheath_axis(v)
            else:visible=0.
        elif is_hand(loc) and kind=="sword":axis=hand_axis(self.views[loc["ref"]],loc["slot"])
        return {"kind":kind,"p":position,"axis":axis,"visibility":visible,"location":loc}
    def set_hand(self,loc,p):
        if not is_hand(loc):return p
        v=self.views[loc["ref"]];actual=v.resolve_hand(loc["slot"],p)
        self.targets[(loc["ref"],loc["slot"])]=actual
        return actual
    def sword_transfer(self,t,p,src,dst):
        drawing=t["action"]=="draw";hand=dst if drawing else src;container=src if drawing else dst
        c=self.props[container["ref"]];l=c["location"];v=self.views[hand["ref"]]
        sv=self.views[l["ref"]];axis=sheath_axis(sv)
        stored=sheath_grip(sv,l["slot"]);clear=plus(stored,axis,-94)
        ready=v.hand(hand["slot"]);ready_axis=hand_axis(v,hand["slot"])
        u=t["progress"] if drawing else 1-t["progress"]
        if u<.22:
            hand_pos=lerp(ready,stored,smooth(u/.22));position=stored;direction=axis
        elif u<.76:
            position=lerp(stored,clear,smooth((u-.22)/.54));hand_pos=position;direction=axis
        else:
            q=smooth((u-.76)/.24)
            position=lerp(clear,ready,q);hand_pos=position
            # Rotate along the short angular arc, not by blending opposite vectors.
            a0=math.atan2(axis[1],axis[0]);a1=math.atan2(ready_axis[1],ready_axis[0])
            angle=a0+((a1-a0+math.pi)%math.tau-math.pi)*q
            direction=(math.cos(angle),math.sin(angle))
        actual=self.set_hand(hand,hand_pos)
        if u>=.22:position=actual
        return position,direction,1.
    def animate(self,t):
        p=self.props[t["prop"]];src=t["source"];dst=t["target"];u=t["progress"]
        a=self.rest({**p,"location":src});b=self.rest({**p,"location":dst})
        if t["action"] in ("draw","sheathe") and p["kind"]=="sword":
            pos,axis,visibility=self.sword_transfer(t,p,src,dst)
        elif t["action"]=="handoff":
            center=lerp(a["p"],b["p"],.5)
            giver=self.views[src["ref"]];receiver=self.views[dst["ref"]]
            # Meet at the midpoint of actor roots, at palm height.
            center=((giver.x+receiver.x)/2,(a["p"][1]+b["p"][1])/2-20)
            if u<.5:
                q=smooth(u*2)
                pos=self.set_hand(src,lerp(a["p"],center,q))
                self.set_hand(dst,lerp(b["p"],center,q))
            else:
                q=smooth((u-.5)*2)
                pos=self.set_hand(dst,lerp(center,b["p"],q))
                self.set_hand(src,lerp(center,a["p"],q))
            axis=a["axis"];visibility=1.
        elif src["kind"]=="container" and is_hand(dst):
            q=smooth(clamp((u-.25)/.75))
            reach=smooth(clamp(u/.25))
            position=lerp(b["p"],a["p"],reach) if u<.25 else lerp(a["p"],b["p"],q)
            pos=self.set_hand(dst,position);axis=b["axis"];visibility=q if a["visibility"]==0 else 1.
        elif dst["kind"]=="container" and is_hand(src):
            q=smooth(clamp(u/.75))
            position=lerp(a["p"],b["p"],q) if u<.75 else lerp(b["p"],a["p"],smooth((u-.75)/.25))
            pos=self.set_hand(src,position);axis=a["axis"];visibility=1-q if b["visibility"]==0 else 1.
        else:
            q=smooth(u);pos=lerp(a["p"],b["p"],q);axis=unit(lerp(a["axis"],b["axis"],q));visibility=1.
            if is_hand(src) and u<.35:self.set_hand(src,lerp(a["p"],pos,clamp(u/.35)))
            if is_hand(dst) and u>.65:pos=self.set_hand(dst,pos)
        self.items[p["id"]]={"kind":p["kind"],"p":pos,"axis":axis,"visibility":visibility,"location":src}

def sword(d,p,axis):
    n=(-axis[1],axis[0])
    def q(u,v=0):return plus(plus(p,axis,u),n,v)
    d.line((q(-14),q(12)),fill=INK,width=10);d.line((q(-13),q(9)),fill="#87554a",width=6)
    d.polygon([q(12,-9),q(83,-6),q(94),q(83,6),q(12,9)],fill="#e9f3f6",outline=INK,width=2)
    d.polygon([q(13),q(94),q(83,6),q(13,8)],fill="#9abfcf")
    d.line((q(14),q(88)),fill="#ffffff",width=2)
    d.line((q(9,-13),q(9,13)),fill=INK,width=8);d.line((q(9,-13),q(9,13)),fill=GOLD,width=4)
    x,y=q(-14);d.ellipse((x-4,y-4,x+4,y+4),fill=GOLD,outline=INK)

def container(d,item,view):
    kind=item["kind"];x,y=item["p"];loc=item["location"]
    if kind=="sheath":
        axis=sheath_axis(view);end=plus((x,y),axis,88)
        d.line(((x,y),end),fill=INK,width=19);d.line(((x,y),end),fill="#414c5b",width=14)
        d.line(((x,y),plus((x,y),axis,9)),fill=GOLD,width=16)
        d.line((plus(end,axis,-7),end),fill=GOLD,width=14)
    elif kind=="bag":
        d.rounded_rectangle((x-19,y-16,x+19,y+24),radius=8,fill="#a87849",outline=INK,width=3)
        d.rounded_rectangle((x-20,y-16,x+20,y+4),radius=6,fill="#d0a46b",outline=INK,width=2)
        d.rectangle((x-4,y-1,x+4,y+7),fill=GOLD,outline=INK)
    elif kind=="ring":
        d.ellipse((x-6,y-5,x+6,y+5),outline=GOLD,width=3)
        d.ellipse((x-3,y-7,x+3,y-1),fill="#78c8cb",outline=INK)

def small_prop(d,item):
    x,y=item["p"];s=item["visibility"]
    if s<.04:return
    if item["kind"]=="book":
        w=14*s;h=18*s
        d.rounded_rectangle((x-w,y-h,x+w,y+h),radius=max(1,round(3*s)),fill="#456b70",outline=INK,width=2)
        d.rectangle((x-w+4*s,y-h+5*s,x+w-3*s,y+h-4*s),fill="#e8d7ad")
        d.line((x,y-h+5*s,x,y+h-4*s),fill="#8e805e",width=1)
    elif item["kind"]=="medicine":
        r=7*s;d.ellipse((x-r,y-r,x+r,y+r),fill="#eabf69",outline=INK,width=2)
    elif item["kind"]=="sword":sword(d,(x,y),item["axis"])

def draw_cast(im,snapshot,views,sprite,shadows=True):
    views=[replace(v,altitude=snapshot["actors"][v.actor]["altitude"]) for v in views]
    layout=Layout(snapshot,views);d=ImageDraw.Draw(im)
    if shadows:
        for v in views:
            # Ground shadow remains on the courtyard, even while airborne.
            r=max(24,58-v.altitude*.22);d.ellipse((v.x-r,v.y-8,v.x+r,v.y+15),fill="#63716d")
    for v in views:
        if v.motion is not None:
            from motion_adapter import paint
            paint(im,v,layout.targets)
            continue
        targets=[]
        for slot in ("left_hand","right_hand"):
            p=layout.targets.get((v.actor,slot))
            targets.append(None if p is None else tuple(round(c,2) for c in v.local(p)))
        sp=sprite(v.role,v.face,v.pose,v.mouth,v.blink,False,v.tick,v.speaking,v.gait,True,*targets,expression=v.expression,gaze=v.gaze,eyelid=v.eyelid,mouth_level=v.mouth_level)
        im.paste(sp,v.origin(),sp)
    d=ImageDraw.Draw(im)
    for item in layout.items.values():
        if item["kind"]=="sword" and item["visibility"]>0:small_prop(d,item)
    for item in layout.items.values():
        if item["kind"] in ("sheath","bag","ring") and item["visibility"]>0:
            loc=item["location"]
            if loc["kind"]=="actor":container(d,item,layout.views[loc["ref"]])
    for item in layout.items.values():
        if item["kind"] in ("book","medicine"):small_prop(d,item)
    # Grip is foreground: weapon / book must not cover the palm.
    for id,item in layout.items.items():
        loc=item["location"]
        if is_hand(loc) and item["visibility"]>.1:
            v=layout.views[loc["ref"]]
            hand=layout.targets.get((v.actor,loc["slot"]),v.hand(loc["slot"]))
            if math.dist(hand,item["p"])<14:
                x,y=hand;d.ellipse((x-7,y-7,x+7,y+7),fill=profile(v.role).skin,outline=INK,width=2)
    for (actor,slot),(x,y) in layout.targets.items():
        d.ellipse((x-7,y-7,x+7,y+7),fill=profile(layout.views[actor].role).skin,outline=INK,width=2)
    for v in views:
        if v.altitude>1:
            t=snapshot["frame"]/24
            cx,cy=v.x,v.y-v.altitude-90
            for k in range(8):
                a=k*math.tau/8+t*.8;r=72+8*math.sin(t*2+k)
                x=cx+math.cos(a)*r;y=cy+math.sin(a)*r*.65
                d.ellipse((x-2,y-2,x+2,y+2),fill="#f7d98e")
    return layout

def duel_story(starts,lines):
    first={};last={}
    for f,line in zip(starts,lines):
        first.setdefault(line["beat"],f);last[line["beat"]]=f
    draw=first["challenge"];store=first["magic"]
    actors=[Actor("hero",frozenset()),Actor("girl",frozenset())]
    props=[Prop("sheath","sheath",at("girl","waist_right"),1,("sword",)),Prop("sword","sword",inside("sheath"))]
    return Story(actors,props,[Event(draw,draw+min(36,first["duel"]-draw),"girl","draw","sword",at("girl","right_hand")),
                                Event(store,store+min(36,first["ending"]-store),"girl","sheathe","sword",inside("sheath"))])

def showcase_story():
    actors=[Actor("hero",frozenset(),0,0),Actor("girl",frozenset({"fly","telekinesis","dimension_storage"}),90,0)]
    props=[Prop("sheath","sheath",at("girl","waist_right"),1,("sword",)),Prop("sword","sword",inside("sheath")),
           Prop("bag","bag",at("hero","back"),4),Prop("book","book",inside("bag")),
           Prop("ring","ring",at("girl","ring"),3,magical=True),Prop("pill","medicine",inside("ring"))]
    events=[Event(12,48,"girl","draw","sword",at("girl","right_hand")),
            Event(72,96,"girl","levitate","sword",Location("floating","girl")),
            Event(120,144,"girl","catch","sword",at("girl","right_hand")),
            Event(156,192,"girl","sheathe","sword",inside("sheath")),
            Event(204,240,"hero","retrieve","book",at("hero","right_hand")),
            Event(264,300,"hero","handoff","book",at("girl","right_hand")),
            Event(312,348,"girl","handoff","book",at("hero","right_hand")),
            Event(360,396,"hero","store","book",inside("bag")),
            Event(408,432,"girl","summon","pill",at("girl","right_hand")),
            Event(444,468,"girl","return_magic","pill",inside("ring")),
            Event(480,516,"girl","takeoff",altitude=90),
            Event(540,564,"girl","hover",altitude=112),
            Event(588,624,"girl","land",altitude=0)]
    return Story(actors,props,events)
