"""Rig V2.1: compact EVA chibi proportions and depth-aware pose evaluation.
Units are design pixels, +Y up, +Z forward, anatomical +X right.
No legacy arm/leg sine rig; immutable joints and explicit world contacts.
"""
from dataclasses import dataclass
from math import sin,cos,sqrt,pi,acos,atan2,isfinite
from types import MappingProxyType

FPS=24
THIGH,SHIN=26.,25.
UPPER,FORE=27.,25.
HEEL,BALL,TOE=-7.,9.,14.
ANKLE=9.
STEP=18.
DISTANCE=STEP*6
REST_PELVIS=ANKLE+50.7
LANDS=(18,30,42,54,66,78,90)
END=108

def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,s):return tuple(x*s for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def length(a):return sqrt(dot(a,a))
def unit(a):
    n=length(a)
    if n<1e-9:raise ValueError("Degenerate vector")
    return mul(a,1/n)
def mix(a,b,u):return add(a,mul(sub(b,a),u))
def clamp(u,lo=0.,hi=1.):return min(hi,max(lo,u))
def smooth(u):
    u=clamp(u);return u*u*(3-2*u)
def yaw(p,a):
    x,y,z=p;return (x*cos(a)+z*sin(a),y,-x*sin(a)+z*cos(a))
def rad(a):return a*pi/180
def curve(keys,t):
    if t<=keys[0][0]:return keys[0][1]
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if t<=b:return x+(y-x)*smooth((t-a)/(b-a))
    return keys[-1][1]
def root_path(f,step=STEP,count=6):
    # Cubic Hermite with a constant interior cadence and eased entrance/exit.
    distance=step*count;last=18+12*count;end=last+18
    keys=[(0,0.,0.),(8,0.,0.),(18,step*.5,step/12),
          *[(18+12*i,step*(i+.5),step/12) for i in range(1,count)],
          (last,distance,0.),(end,distance,0.)]
    for (a,x,m),(b,y,n) in zip(keys,keys[1:]):
        if f<=b:
            u=clamp((f-a)/(b-a));v=b-a
            return (2*u**3-3*u*u+1)*x+(u**3-2*u*u+u)*v*m+(-2*u**3+3*u*u)*y+(u**3-u*u)*v*n
    return keys[-1][1]

@dataclass(frozen=True)
class Foot:
    ankle:tuple
    heel:tuple
    ball:tuple
    toe:tuple
    contact:str
    anchor:tuple|None

def sole(x,z,angle,pivot=0.,height=0.,contact="swing"):
    # Rotate about the specified physical contact, not shoe center.
    a=rad(angle);c,s=cos(a),sin(a)
    def pt(y,q):return (x,height+y*c+(q-pivot)*s,z+y*(-s)+(q-pivot)*c)
    heel=pt(0,HEEL);ball=pt(0,BALL);toe=pt(0,TOE)
    if angle<0:toe=(x,ball[1],ball[2]+TOE-BALL)
    anchor=heel if contact=="heel" else ball if contact=="toe" else (x,height,z) if contact=="flat" else None
    return Foot(pt(ANKLE,0),heel,ball,toe,contact,anchor)

def steps_for(side,step=STEP,count=6):
    return [(t-10,t,step*min(i+1,count)) for i,t in enumerate(range(18,19+12*count,12)) if (i%2==0)==(side==-1)]
def foot_at(f,side,step=STEP,count=6):
    x=side*12.;pos=0.;land=-100.
    for lift,down,dest in steps_for(side,step,count):
        if f<lift:
            age=f-land
            if 0<=age<3:
                return sole(x,pos+HEEL,12*(1-smooth(age/3)),HEEL,contact="heel")
            if f>=lift-3:
                return sole(x,pos+BALL,-24*smooth((f-lift+3)/3),BALL,contact="toe")
            return sole(x,pos,0,contact="flat")
        if f<down:
            u=(f-lift)/(down-lift)
            if u==0:return sole(x,pos+BALL,-24,BALL,contact="toe")
            # Interpolate the anatomical sole center between the two rocker poses.
            a0,a1=rad(-24),rad(12)
            z0=pos+BALL-BALL*cos(a0);z1=dest+HEEL-HEEL*cos(a1)
            y0=-BALL*sin(a0);y1=-HEEL*sin(a1)
            q=smooth(u)
            z=z0+(z1-z0)*q
            angle=curve([(0,-24),(.26,-12),(.65,3),(1,12)],u)
            y=y0+(y1-y0)*q+curve([(0,0),(.27,6),(.56,8),(.83,4),(1,0)],u)
            # The ankle trajectory stays above the floor even on the toe side.
            y=max(y,-min(HEEL*sin(rad(angle)),(BALL if angle<0 else TOE)*sin(rad(angle))))
            return sole(x,z,angle,height=y)
        pos=dest;land=down
    age=f-land
    if 0<=age<3:return sole(x,pos+HEEL,12*(1-smooth(age/3)),HEEL,contact="heel")
    return sole(x,pos,0,contact="flat")

def solve(a,target,l1,l2,pole):
    v=sub(target,a);dist=length(v)
    if dist<1e-7 or dist>l1+l2+1e-6 or dist<abs(l1-l2)+1e-6:
        raise ValueError("Unreachable IK target; adjust blocking")
    u=unit(v);q=sub(pole,mul(u,dot(pole,u)));q=unit(q)
    along=(l1*l1-l2*l2+dist*dist)/(2*dist)
    h=sqrt(max(0,l1*l1-along*along))
    return add(add(a,mul(u,along)),mul(q,h))

@dataclass(frozen=True)
class Pose:
    frame:float
    root:tuple
    joints:object
    feet:object
    facing:float
    hips_yaw:float
    chest_yaw:float
    phase:str

def evaluate(frame,step=STEP,count=6):
    if not 0<step<=20 or not 1<=count<=120:raise ValueError('Invalid chibi walk plan')
    end=36+12*count
    f=clamp(frame,0,end);z=root_path(f,step,count)
    # Neutral first/last stance; authored contact/down/passing/up channels.
    active=smooth((f-5)/10)*(1-smooth((f-(6+12*count))/18))
    phase=((f-18)%24)/24
    half=(phase*2)%1
    body=curve([(0,0),(.25,-2.2),(.5,0),(.75,1.2),(1,0)],half)
    twist=curve([(0,1),(.25,0),(.5,-1),(.75,0),(1,1)],phase)
    hipyaw=rad(6*twist*active);chestyaw=rad(-9*twist*active)
    shift=active*curve([(0,-2),(.25,-3),(.5,2),(.75,3),(1,-2)],phase)
    feet={s:foot_at(f,s,step,count) for s in (-1,1)}
    py=REST_PELVIS+active*(-2.2+body)
    # Keep both legs within range by adjusting pelvis, never planted feet.
    for s in (-1,1):
        o=yaw((s*12.,0.,0.),hipyaw);a=feet[s].ankle
        h2=(shift+o[0]-a[0])**2+(z+o[2]-a[2])**2
        py=min(py,a[1]+sqrt(max(0,50.8**2-h2)))
    pelvis=(shift,py,z)
    lumbar=add(pelvis,(0,19,active*2))
    chest=add(lumbar,(0,33,active*2))
    neck=add(chest,(0,10,active*1))
    head=add(neck,(0,43,1.))
    j={"pelvis":pelvis,"lumbar":lumbar,"chest":chest,"neck":neck,"head":head}
    for s in (-1,1):
        label="L" if s<0 else "R"
        hip=add(pelvis,yaw((s*12.,0.,0.),hipyaw));a=feet[s].ankle
        knee=solve(hip,a,THIGH,SHIN,yaw((0,0,1),hipyaw))
        shoulder=add(chest,yaw((s*29.,3.,0.),chestyaw))
        # Opposite arm travels forward as that foot trails. Authored lagged channels.
        ph=(phase+(0 if s<0 else .5))%1
        a1=rad(active*curve([(0,-19),(.25,-3),(.5,19),(.75,4),(1,-19)],ph))
        bend=rad(9+active*curve([(0,7),(.25,2),(.5,11),(.75,6),(1,7)],(ph+.96)%1))
        elbow=add(shoulder,yaw((s*3.,-sqrt(UPPER**2-9)*cos(a1),sqrt(UPPER**2-9)*sin(a1)),chestyaw))
        a2=a1+bend
        wrist=add(elbow,yaw((0,-FORE*cos(a2),FORE*sin(a2)),chestyaw))
        palm=add(wrist,mul(unit(sub(wrist,elbow)),7.))
        for name,v in (("hip",hip),("knee",knee),("ankle",a),("heel",feet[s].heel),("ball",feet[s].ball),("toe",feet[s].toe),("shoulder",shoulder),("elbow",elbow),("wrist",wrist),("palm",palm)):
            j[name+"_"+label]=v
    return Pose(f,(0,0,z),MappingProxyType(j),MappingProxyType(feet),0.,hipyaw,chestyaw,("CONTACT","DOWN","PASSING","UP")[min(3,int(half*4))] if active>.1 else "STAND")

def flex(p,q,r):return 180-acos(clamp(dot(unit(sub(p,q)),unit(sub(r,q))),-1,1))*180/pi
def project(p,angle):
    # Orthographic view: front=0°, profile=90°. Keep anatomy, not flipped art.
    x,y,z=p;a=rad(angle)
    return (x*cos(a)+z*sin(a),-y,z*cos(a)-x*sin(a))
