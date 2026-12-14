"""Articulated 2D chibi arms and an identifiable, hand-attached jian."""
import math
CANVAS=(520,380)
ORIGIN=(135,40)
def point(p,a,length):
    return (p[0]+math.sin(a)*length,p[1]+math.cos(a)*length)
# One-shot sword strike keys (u, shoulder, elbow, wrist): guard -> overhead
# anticipation -> fast chop -> follow-through -> settle back to guard.
# No continuous loop: the strike only plays when an authored action event runs.
GUARD=(.65,.68,.15)
STRIKE=((0.,)+GUARD,(.30,2.20,-.30,-1.90),(.48,1.35,.25,.15),(.62,.75,.45,1.05),(1.,)+GUARD)
def strike_angles(u):
    if u<=0 or u>=1:return GUARD
    for (t0,*p0),(t1,*p1) in zip(STRIKE,STRIKE[1:]):
        if u<=t1:
            q=(u-t0)/(t1-t0);q=q*q*(3-2*q)
            return tuple(x+(y-x)*q for x,y in zip(p0,p1))
    return GUARD
def walk_swing(side,gait):
    """Arm swing opposite to the same-side leg, read from the actual foot offsets.

    gait=(left_dx,left_lift,right_dx,right_lift,bob) in facing-relative pixels.
    Returns -1..1: +1 means this arm is fully forward (its own foot is behind).
    """
    if not gait:return 0.
    own,other=(gait[0],gait[2]) if side==-1 else (gait[2],gait[0])
    return max(-1.,min(1.,(other-own)/24.))
def back_arm(side,pose,gait,target=None):
    """True when this arm is the trailing walk arm and belongs behind the torso."""
    if target is not None or not gait or not any(gait[:4]):return False
    if pose.startswith("gesture:") or (side==1 and pose in ("ready","attack")):return False
    return walk_swing(side,gait)<-.2
def arm_joints(side,pose,tick,speaking=False,gait=None):
    """Forward kinematics: independent shoulder, elbow, wrist; lengths stay fixed.

    speaking no longer adds automatic arm waving; talking gestures come only from
    authored acting cues (pose "gesture:*").
    """
    t=math.tau*(tick%24)/24
    shoulder=(260+side*29,213)
    walking=bool(gait) and any(gait[:4])
    if pose=="attack" and side==1:
        a,b,w=strike_angles(max(0,min(23,tick))/23)
    elif pose=="ready" and side==1:
        a,b,w=GUARD
    elif pose.startswith("gesture:"):
        name=pose.split(":",1)[1]
        u=math.sin(math.pi*max(0,min(24,tick))/24)**2
        rest=(side*.32,-side*.16,0.)
        poses={
            "explain":(side*(.70 if side==1 else .25),side*(1.03 if side==1 else .15),side*.12),
            "plead":(-side*.22,-side*1.95,side*.08),
            "shrug":(side*1.05,side*.95,side*.12),
            "salute":(side*.18,-side*1.75,side*.1),
            "think":((-.42 if side==1 else -.18),(-2.05 if side==1 else .22),0.),
            "celebrate":(side*1.75,side*.75,0.),
        }
        a,b,w=(x+(y-x)*u for x,y in zip(rest,poses.get(name,rest)))
    elif pose=="walk" or walking:
        # Sagittal pendulum: forward is +x in facing space for BOTH arms, so the
        # two arms move in opposite directions instead of mirroring outwards.
        s=walk_swing(side,gait)
        # Forward arm bends at the elbow; trailing arm stays long and is drawn
        # behind the torso (see back_arm), so the two arms never read as a mirror.
        a=side*.13+.36*s
        b=.06+.50*max(0.,s)
        w=.10*s
    else:
        a=side*(.32+.05*math.sin(t));b=-side*.16;w=0.
    elbow=point(shoulder,a,36)
    wrist=point(elbow,a+b,34)
    hand=point(wrist,a+b+w,10)
    return shoulder,elbow,wrist,hand,a+b+w

def sword_geometry(hand,angle):
    """Straight double edged blade; guard, grip and pommel share hand transform."""
    # Direction points up and outward; wrist angle drives it.
    a=max(.35,min(1.35,angle-.12))
    axis=(math.sin(a),-math.cos(a));normal=(-axis[1],axis[0])
    def p(u,v=0):return (hand[0]+axis[0]*u+normal[0]*v,hand[1]+axis[1]*u+normal[1]*v)
    return {"blade":[p(14,-10),p(108,-8),p(132),p(108,8),p(14,10)],
            "facet":[p(14),p(132),p(108,8),p(14,10)],
            "grip":[p(-20),p(12)],"guard":[p(12,-20),p(12,20)],
            "pommel":p(-22),"ridge":[p(15),p(127)]}
def draw_sword(d,hand,angle):
    g=sword_geometry(hand,angle)
    d.line(g["grip"],fill="#273039",width=13)
    d.line(g["grip"],fill="#7e4541",width=7)
    d.polygon(g["blade"],fill="#eef6f9",outline="#253849",width=3)
    d.polygon(g["facet"],fill="#93b9ca")
    d.line(g["ridge"],fill="#f9ffff",width=2)
    d.line(g["guard"],fill="#333542",width=12)
    d.line(g["guard"],fill="#dfae56",width=7)
    x,y=g["pommel"];d.ellipse((x-6,y-6,x+6,y+6),fill="#dfae56",outline="#333542",width=2)
def sleeve(d,a,b,r0,r1,color,ink):
    dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
    nx,ny=-dy/length,dx/length
    p=[(a[0]+nx*r0,a[1]+ny*r0),(b[0]+nx*r1,b[1]+ny*r1),(b[0]-nx*r1,b[1]-ny*r1),(a[0]-nx*r0,a[1]-ny*r0)]
    d.polygon(p,fill=color,outline=ink,width=2)
def reach_joints(side,target):
    """Analytic IK for a 36px upper arm and 34+10px forearm/hand.
    The palm, not the wrist, is the attachment anchor.
    """
    sh=(260+side*29,213)
    vx,vy=target[0]-sh[0],target[1]-sh[1]
    distance=math.hypot(vx,vy)
    if distance<1e-6:vx,vy,distance=0.,1.,1.
    r=max(8.001,min(79.999,distance))
    ux,uy=vx/distance,vy/distance
    hand=(sh[0]+ux*r,sh[1]+uy*r)
    along=(36**2-44**2+r*r)/(2*r)
    height=math.sqrt(max(0,36**2-along**2))
    el=(sh[0]+ux*along-side*uy*height,sh[1]+uy*along+side*ux*height)
    wx,wy=(hand[0]-el[0])/44,(hand[1]-el[1])/44
    wr=(el[0]+34*wx,el[1]+34*wy)
    return sh,el,wr,hand,math.atan2(wx,wy)

def draw_arm(d,side,pose,tick,speaking,robe,light,skin,ink,weapon=False,target=None,accent="#dfb775",gait=None):
    sh,el,wr,hand,angle=reach_joints(side,target) if target is not None else arm_joints(side,pose,tick,speaking,gait)
    sleeve(d,sh,el,13,16,robe,ink)
    x,y=el;d.ellipse((x-14,y-14,x+14,y+14),fill=robe,outline=ink,width=2)
    sleeve(d,el,wr,15,11,light,ink)
    sleeve(d,point(wr,angle+math.pi,6),wr,12,12,accent,ink)
    if weapon:draw_sword(d,hand,angle)
    x,y=hand;d.ellipse((x-9,y-9,x+9,y+9),fill=skin,outline=ink,width=2)
