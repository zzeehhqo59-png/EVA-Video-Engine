"""Distance-driven two-bone chibi legs with explicit ground contact.

Original implementation based on the animation references in ANIMATION_GUIDE.md.
All positions are in procedural sprite pixels; no imported artwork.
"""
import math

FLOOR=325
REST=(0,0,0,0,0)
LEG=31.
def smooth(x):
    x=max(0.,min(1.,x))
    return x*x*(3-2*x)

def foot_targets(a,b,t,seconds):
    """Return root and world-space foot anchors, heights, active foot and phase.

    Foot anchors exclude each leg's static lateral offset. The support anchor
    stays unchanged during every swing, including the stationary settle step.
    """
    if seconds<=0:raise ValueError("Nonpositive walk duration")
    dist=abs(b-a)
    if dist<1e-8 or t<=0:return a,(a,a),(0.,0.),None,0.
    if t>=seconds:return b,(b,b),(0.,0.),None,0.
    steps=max(1,math.ceil(dist/28.))
    delta=(b-a)/steps
    move_time=seconds*.84
    def anchor(i,n):
        # Foot i last landed at the end of a step of its parity.
        last=n-1 if (n-1)%2==i else n-2
        return a+delta*(last+1) if last>=0 else a
    if t<move_time:
        progress=smooth(t/move_time)*steps
        n=min(steps-1,int(progress));u=progress-n
        root=a+delta*progress
        moving=n%2
        feet=[anchor(i,n) for i in (0,1)]
        feet[moving]+=(a+delta*(n+1)-feet[moving])*smooth(u)
        lifts=[0.,0.];lifts[moving]=12.*math.sin(math.pi*u)
        return root,tuple(feet),tuple(lifts),moving,(progress/2)%1.
    # One final quiet foot placement: body remains stationary.
    u=(t-move_time)/(seconds-move_time)
    moving=steps%2
    feet=[anchor(i,steps) for i in (0,1)]
    feet[moving]+=(b-feet[moving])*smooth(u)
    lifts=[0.,0.];lifts[moving]=8.*math.sin(math.pi*u)
    return b,tuple(feet),tuple(lifts),moving,((steps+u)/2)%1.

def travel(a,b,t,seconds,face):
    root,feet,lifts,moving,phase=foot_targets(a,b,t,seconds)
    if moving is None:return root,REST,0,False
    # 1px quantization bounds cache growth and ground slip; no global sprite bounce.
    bob=round(-3*math.sin(math.pi*(phase*2%1)))
    gait=(round((feet[0]-root)*face),round(lifts[0]),round((feet[1]-root)*face),round(lifts[1]),bob)
    return root,gait,int(phase*24)%24,True

def leg_joints(gait,side):
    i=0 if side==-1 else 2
    dx,lift,bob=gait[i],gait[i+1],gait[4]
    hip=(260+side*12,268+bob)
    ankle=(260+side*12+dx,FLOOR-11-lift)
    vx,vy=ankle[0]-hip[0],ankle[1]-hip[1]
    r=math.hypot(vx,vy)
    if not 0<r<2*LEG:raise ValueError("Leg target outside joint reach")
    # Analytic two-link IK, fixed segment lengths and forward knee bend.
    h=math.sqrt(LEG*LEG-(r/2)**2)
    knee=((hip[0]+ankle[0])/2+vy/r*h,(hip[1]+ankle[1])/2-vx/r*h)
    return hip,knee,ankle

def draw_leg(d,gait,side,ink,trousers=None,boots="#28373e"):
    h,k,a=leg_joints(gait,side)
    color=trousers or ("#344b55" if side==-1 else "#47606b")
    d.line([h,k,a],fill=ink,width=22,joint="curve")
    d.line([h,k,a],fill=color,width=16,joint="curve")
    x,y=a
    d.rounded_rectangle((x-10,y-8,x+20,y+11),radius=6,fill=boots,outline=ink,width=2)
    d.line((x-6,y+8,x+16,y+8),fill="#74858a",width=2)
