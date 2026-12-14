"""Production adapter for the accepted V2.1 walking mechanics.
The immutable gait pose supplies screen-space body/limb anchors to both
art and prop layout. No legacy leg fallback in the duel renderer.
"""
from dataclasses import dataclass
from functools import lru_cache
from math import sin,radians,ceil,hypot,sqrt
from eva_motion.rig import evaluate,project,UPPER,FORE,clamp,smooth
from eva_motion.preview import draw_character
from arm_rig import arm_joints

ANGLE=58.
@dataclass(frozen=True)
class Motion:
    pose:object
    angle:float
    origin_x:float
    def xy(self,p,ground):
        x,y,_=project(p,self.angle)
        return (self.origin_x+x,ground+y)
    @property
    def x(self):return self.xy(self.pose.root,0)[0]
    def joints(self,slot,ground):
        suffix="L" if slot=="left_hand" else "R"
        return tuple(self.xy(self.pose.joints[k+"_"+suffix],ground) for k in ("shoulder","elbow","wrist","palm"))

@lru_cache(maxsize=4)
def standing_pose():return evaluate(0)
def stand(x,face):return Motion(standing_pose(),ANGLE*face,x)

def move(a,b,elapsed,seconds,face):
    """Retarget the step distance, not the bones or screen coordinates.
    Reverse traversal of the existing contact sequence is a provisional
    retreat; it still needs an authored backward-walk clip.
    """
    if seconds<=0:raise ValueError("Invalid walk duration")
    if abs(b-a)<1e-7 or elapsed<=0:return stand(a,face)
    if elapsed>=seconds:return stand(b,face)
    angle=ANGLE*face
    distance=abs(b-a)/sin(radians(ANGLE))
    count=max(1,ceil(distance/20.))
    step=distance/count
    forward=(b-a)*face>0
    end=36+12*count
    t=elapsed/seconds*end
    return Motion(evaluate(t if forward else end-t,step,count),angle,a if forward else b)

def direction(a,b):
    x,y=b[0]-a[0],b[1]-a[1];r=hypot(x,y)
    return (x/r,y/r) if r>1e-8 else (0.,1.)

def reach(shoulder,target,pole):
    """Planar arm IK for intentional gestures and prop targets.
    The projected arm uses a contiguous sleeve and a shared palm anchor.
    """
    dx,dy=direction(shoulder,target)
    r=clamp(hypot(target[0]-shoulder[0],target[1]-shoulder[1]),.01+abs(UPPER-FORE-7),UPPER+FORE+7-.01)
    palm=(shoulder[0]+dx*r,shoulder[1]+dy*r)
    along=(UPPER**2-(FORE+7)**2+r*r)/(2*r)
    h=sqrt(max(0,UPPER**2-along*along))
    elbow=(shoulder[0]+dx*along-dy*h*pole,shoulder[1]+dy*along+dx*h*pole)
    ux,uy=direction(elbow,palm)
    wrist=(elbow[0]+FORE*ux,elbow[1]+FORE*uy)
    return shoulder,elbow,wrist,palm

def arm(view,slot,target=None):
    default=view.motion.joints(slot,view.y-view.altitude)
    shoulder=default[0]
    side=-1 if slot=="left_hand" else 1
    # Guard arm stays stable during a walk; free arm retains gait opposition.
    # A single authored flourish uses normalized 0..24 progress, not a loop.
    if target is None and slot=="right_hand" and (view.armed or view.pose in ("ready","attack")):
        if view.pose=="attack":
            u=clamp(view.tick/24)
            keys=((0,30,24),(.24,13,-36),(.50,55,-5),(.73,40,23),(1,30,24))
            for (a,x,y),(b,xx,yy) in zip(keys,keys[1:]):
                if u<=b:
                    q=smooth((u-a)/(b-a));target=(shoulder[0]+view.face*(x+(xx-x)*q),shoulder[1]+y+(yy-y)*q);break
        else:target=(shoulder[0]+view.face*30,shoulder[1]+24)
    elif target is None and view.pose.startswith("gesture:"):
        sh,_,_,hand,_=arm_joints(side,view.pose,view.tick)
        target=(shoulder[0]+(hand[0]-sh[0])*view.face*.70,shoulder[1]+(hand[1]-sh[1])*.70)
    if target is None:return default
    return reach(shoulder,target,-view.face if slot=="right_hand" else view.face)

def sword_axis(view,slot):
    if slot=="right_hand":
        if view.pose=="attack":
            u=clamp(view.tick/24)
            # Art-directed blade orientation; same timeline as the gesture.
            from math import cos
            a=radians(-30+115*smooth(u/.5)) if u<=.5 else radians(85-55*smooth((u-.5)/.5))
            return (view.face*sin(a),-cos(a))
        return (view.face*.50,-sqrt(.75))
    a=arm(view,slot)
    dx,dy=direction(a[1],a[3]);return (dx,-abs(dy))

def paint(im,view,targets):
    arms={}
    for slot,s in (("left_hand","L"),("right_hand","R")):
        arms[s]=arm(view,slot,targets.get((view.actor,slot)))
    draw_character(im,view.motion.pose,view.motion.angle,view.role,
                   (view.motion.origin_x,view.y-view.altitude),arms=arms,
                   expression=view.expression,gaze=view.gaze,eyelid=view.eyelid,mouth=view.mouth_level)
