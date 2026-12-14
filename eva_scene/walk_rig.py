"""Distance-driven two-bone chibi legs with planted feet and a constant-speed root.

Original implementation based on ANIMATION_GUIDE.md and docs/EVA_MOTION_RESEARCH_V2.md.
All positions are in procedural sprite pixels; no imported artwork.

Gait model (vivi-upgrade):
- The root follows a trapezoid velocity profile: short ease-in / ease-out, then a
  constant cruise speed. No smoothstep over the whole path (that made the walk race
  in the middle).
- Steps are scheduled by travelled DISTANCE, not by time. Step k owns the distance
  window [(k-0.5)*stride, (k+0.5)*stride]; only foot k%2 moves inside it, the other
  foot is planted at a fixed world x. The first and last steps are half steps, so
  the character starts and ends with feet together and the body never moves
  without a matching footfall.
- 20% of every window is double support (both feet down); the swing uses the rest.
- Feet land half a stride ahead of / behind the root, so the stance is symmetric.
- Leg bones are 24.5 px: the neutral stance is close to straight (about 8 px knee
  offset instead of the old 21 px deep bend). Hip and ankle anchors are unchanged,
  so the original sprite proportions stay the same.
"""
import math

FLOOR=325
REST=(0,0,0,0,0)
LEG=24.5
HIP_Y=268
STRIDE=22.
DOUBLE_SUPPORT=.2
SWING_LIFT=7.

def smooth(x):
    x=max(0.,min(1.,x))
    return x*x*(3-2*x)

def ramp_seconds(seconds):
    return min(.45,seconds*.2)

def distance_progress(t,seconds):
    """Normalized distance 0..1 for a trapezoid velocity profile."""
    if t<=0:return 0.
    if t>=seconds:return 1.
    r=ramp_seconds(seconds);v=1./(seconds-r)
    if t<r:return .5*v*t*t/r
    if t>seconds-r:
        q=seconds-t
        return 1.-.5*v*q*q/r
    return .5*v*r+v*(t-r)

def plan(a,b):
    dist=abs(b-a)
    steps=max(2,round(dist/STRIDE))
    return steps,(b-a)/steps

def foot_targets(a,b,t,seconds):
    """Return root, world-space foot anchors, lifts, active foot and gait phase.

    Foot anchors exclude each leg's static lateral offset. The planted foot of the
    current window never moves.
    """
    if seconds<=0:raise ValueError("Nonpositive walk duration")
    dist=abs(b-a)
    if dist<1e-8 or t<=0:return a,(a,a),(0.,0.),None,0.
    if t>=seconds:return b,(b,b),(0.,0.),None,0.
    steps,delta=plan(a,b)
    d=distance_progress(t,seconds)*steps        # travelled distance in steps
    root=a+delta*d
    def landing(k):
        # Step k lands half a stride ahead of the root position at its window end;
        # the final step (k == steps) closes the feet together at b.
        if k<0:return a
        return b if k>=steps-1 else a+delta*(k+1)
    k=min(steps,int(d+.5))
    lo=max(0.,k-.5);hi=min(float(steps),k+.5)
    frac=(d-lo)/max(1e-9,hi-lo)
    u=smooth((frac-DOUBLE_SUPPORT/2)/(1-DOUBLE_SUPPORT))
    moving=k%2
    feet=[0.,0.]
    for i in (0,1):
        # Last landed step of foot i before window k.
        last=k-1 if (k-1)%2==i else k-2
        feet[i]=landing(last)
    start=feet[moving];dest=landing(k)
    feet[moving]=start+(dest-start)*u
    lifts=[0.,0.]
    if 0<u<1:lifts[moving]=SWING_LIFT*math.sin(math.pi*u)*(1. if abs(dest-start)>1e-6 else 0.)
    return root,tuple(feet),tuple(lifts),moving,((d+.5)/2)%1.

def footfalls(a,b,seconds,fps=24):
    """Frames (relative to walk start) where a swing foot touches down."""
    out=[];prev=None
    for f in range(0,int(math.ceil(seconds*fps))+1):
        _,_,lifts,moving,_=foot_targets(a,b,f/fps,seconds)
        lifted=moving is not None and lifts[moving]>0
        if prev is not None and prev[0] and not lifted:out.append(f)
        prev=(lifted,moving)
    return out

def travel(a,b,t,seconds,face):
    root,feet,lifts,moving,phase=foot_targets(a,b,t,seconds)
    if moving is None:return root,REST,0,False
    # Integer offsets relative to the rounded root keep planted feet pixel-stable
    # in world space (the sprite origin is also placed at the rounded root).
    r=round(root)
    dl=face*(round(feet[0])-r);dr=face*(round(feet[1])-r)
    spread=abs(feet[0]-feet[1])/max(1.,2*abs(b-a)/plan(a,b)[0])
    # Down on double support (feet apart), up on passing (feet together).
    bob=round(2.5*min(1.,spread)-.8)
    gait=(dl,round(lifts[0]),dr,round(lifts[1]),bob)
    return root,gait,int(phase*24)%24,True

def leg_joints(gait,side):
    i=0 if side==-1 else 2
    dx,lift,bob=gait[i],gait[i+1],gait[4]
    hip=(260+side*12,HIP_Y+bob)
    ankle=(260+side*12+dx,FLOOR-11-lift)
    vx,vy=ankle[0]-hip[0],ankle[1]-hip[1]
    r=math.hypot(vx,vy)
    if not 0<r<2*LEG:raise ValueError("Leg target outside joint reach")
    # Analytic two-link IK, fixed segment lengths and forward knee bend.
    h=math.sqrt(max(0.,LEG*LEG-(r/2)**2))
    knee=((hip[0]+ankle[0])/2+vy/r*h,(hip[1]+ankle[1])/2-vx/r*h)
    return hip,knee,ankle

def draw_leg(d,gait,side,ink,trousers=None,boots="#28373e"):
    h,k,a=leg_joints(gait,side)
    color=trousers or ("#344b55" if side==-1 else "#47606b")
    d.line([h,k,a],fill=ink,width=22,joint="curve")
    d.line([h,k,a],fill=color,width=16,joint="curve")
    x,y=a
    # Toe-off: the boot pivots on the ball while the foot is lifted.
    i=0 if side==-1 else 2
    tilt=min(6,gait[i+1])
    d.polygon([(x-10,y-8+tilt),(x+14,y-8),(x+20,y+3),(x+20,y+11),(x-10,y+11+tilt)],fill=boots,outline=ink)
    d.line((x-6,y+8+tilt,x+16,y+8),fill="#74858a",width=2)
