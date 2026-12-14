"""Articulated 2D chibi arms and an identifiable, hand-attached jian."""
import math
CANVAS=(520,380)
ORIGIN=(135,40)
def point(p,a,length):
    return (p[0]+math.sin(a)*length,p[1]+math.cos(a)*length)
def arm_joints(side,pose,tick,speaking=False):
    """Forward kinematics: independent shoulder, elbow, wrist; lengths stay fixed."""
    t=math.tau*(tick%24)/24
    shoulder=(260+side*29,213)
    if pose=="attack" and side==1:
        a=1.05+.58*math.sin(t);b=-.52+.67*math.cos(t);w=.18*math.sin(t)
    elif pose=="ready" and side==1:
        a=.65;b=.68;w=.15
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
    elif pose=="walk":
        a=side*(.24+.45*math.sin(t));b=.22*side;w=.12*math.sin(t)
    elif speaking and side==1:
        a=.50+.23*math.sin(t);b=.45+.36*math.cos(t);w=.15*math.sin(t)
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

def draw_arm(d,side,pose,tick,speaking,robe,light,skin,ink,weapon=False,target=None,accent="#dfb775"):
    sh,el,wr,hand,angle=reach_joints(side,target) if target is not None else arm_joints(side,pose,tick,speaking)
    sleeve(d,sh,el,13,16,robe,ink)
    x,y=el;d.ellipse((x-14,y-14,x+14,y+14),fill=robe,outline=ink,width=2)
    sleeve(d,el,wr,15,11,light,ink)
    sleeve(d,point(wr,angle+math.pi,6),wr,12,12,accent,ink)
    if weapon:draw_sword(d,hand,angle)
    x,y=hand;d.ellipse((x-9,y-9,x+9,y+9),fill=skin,outline=ink,width=2)
