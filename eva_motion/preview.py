"""Motion review renderer: no camera cuts, lighting, magic, or dialogue.
Uses the existing hero/girl palette, freshly drawn directional art.
"""
import argparse,json,math,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from rig import evaluate,project,yaw,add,sub,mul,unit,END,FPS,rad

W,H=960,540
INK="#283441";BG="#e7e2d8";FLOOR=448
ROOT=Path(__file__).resolve().parents[1]
PROFILES=json.loads((ROOT/"eva_scene/characters.json").read_text(encoding="utf8"))["characters"]
def dark(c,f=.78):
    return tuple(round(int(c[i:i+2],16)*f) for i in (1,3,5))
def label(d,xy,s,size=20,fill="#34424a",anchor="mm"):
    f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",size)
    d.text(xy,s,font=f,fill=fill,anchor=anchor)
def polygon(d,p,fill,width=2):
    d.polygon(p,fill=fill);d.line([*p,p[0]],fill=INK,width=width,joint="curve")
def contour(d,pts,radii,fill,scale):
    # A single tapered outline across a joint, rather than stacked elbow balls.
    normals=[]
    for i,p in enumerate(pts):
        a=pts[max(0,i-1)];b=pts[min(len(pts)-1,i+1)]
        dx,dy=b[0]-a[0],b[1]-a[1];n=max(.001,math.hypot(dx,dy))
        normals.append((-dy/n,dx/n))
    left=[(p[0]+n[0]*r*scale,p[1]+n[1]*r*scale) for p,n,r in zip(pts,normals,radii)]
    right=[(p[0]-n[0]*r*scale,p[1]-n[1]*r*scale) for p,n,r in zip(pts,normals,radii)]
    polygon(d,left+right[::-1],fill,max(1,round(scale*1.3)))
def oval(d,p,rx,ry,fill,scale,outline=INK):
    x,y=p;d.ellipse((x-rx*scale,y-ry*scale,x+rx*scale,y+ry*scale),fill=fill,outline=outline,width=max(1,round(scale*1.4)))
def draw_character(im,pose,angle,role,origin,scale=1.7,overlay=False):
    p=PROFILES[role];j=pose.joints;d=ImageDraw.Draw(im)
    def proj(v):
        x,y,z=project(v,angle);return (origin[0]+x*scale,origin[1]+y*scale,z)
    def xy(v):return proj(v)[:2]
    def J(k):return xy(j[k])
    def depth(k):return proj(j[k])[2]
    def local(center,a,pts):return [xy(add(center,yaw(q,a))) for q in pts]
    near=max(("L","R"),key=lambda s:depth("shoulder_"+s));far="R" if near=="L" else "L"
    # Camera faces from positive projected depth: far side is painted first.
    def leg(s):
        f=pose.feet[-1 if s=="L" else 1];shade=p["trousers"] if s==near else dark(p["trousers"])
        contour(d,[J("hip_"+s),J("knee_"+s),J("ankle_"+s)],[9,7.5,6.5],shade,scale)
        # Shoe upper follows ankle/heel/ball. Toe articulation shares sole geometry.
        side=5.6
        heel,ball,toe,a=f.heel,f.ball,f.toe,f.ankle
        top=add(a,(0,2,0))
        corners=[]
        for v in (heel,ball,toe,top):
            corners.extend([xy(add(v,(-side,0,0))),xy(add(v,(side,0,0)))])
        polygon(d,hull(corners),p["boots"] if s==near else dark(p["boots"]),max(1,round(scale)))
        d.line([xy(heel),xy(ball),xy(toe)],fill="#849098",width=max(1,round(scale)))
    def arm(s):
        col=p["primary"] if s==near else dark(p["primary"])
        shoulder,elbow,wrist,palm=[J(k+"_"+s) for k in ("shoulder","elbow","wrist","palm")]
        contour(d,[shoulder,elbow,wrist],[10,9,7],col,scale)
        d.line([wrist,(wrist[0]+(elbow[0]-wrist[0])*.17,wrist[1]+(elbow[1]-wrist[1])*.17)],fill=p["accent"],width=max(2,round(6*scale)))
        # Relaxed hand follows forearm; tapered shape rather than circular joint.
        v=unit(sub(j["palm_"+s],j["wrist_"+s]))
        tip=xy(add(j["palm_"+s],mul(v,4.)))
        contour(d,[wrist,palm,tip],[4.7,5.3,3.5],p["skin"],scale)
    leg(far);arm(far);leg(near)
    pelvis,chest=j["pelvis"],j["chest"]
    # Waist and ribcage are independent cross sections; continuous torso surface.
    waist=local(pelvis,pose.hips_yaw,[(-15,4,-10),(15,4,-10),(15,4,10),(-15,4,10)])
    rib=local(chest,pose.chest_yaw,[(-22,5,-11),(22,5,-11),(22,5,11),(-22,5,11)])
    hem=local(pelvis,pose.hips_yaw,[(-20,-15,-14),(20,-15,-14),(20,-15,14),(-20,-15,14)])
    if role=="girl":
        hc=J("head");oval(d,(hc[0]-11*scale*math.sin(rad(angle)),hc[1]+16*scale),25,42,p["hair"],scale)
    polygon(d,hull(waist+rib+hem),p["primary"])
    front=local(chest,pose.chest_yaw,[(-17,6,12),(0,-10,14),(17,6,12)])
    d.line(front,fill=p["secondary"],width=max(3,round(5*scale)),joint="curve")
    belt=local(pelvis,pose.hips_yaw,[(-17,5,12),(17,5,12)])
    d.line(belt,fill=INK,width=round(7*scale));d.line(belt,fill=p["accent"],width=round(4*scale))
    arm(near)
    # Head art is drawn with view-dependent silhouette and facial landmarks.
    hx,hy=J("head");a=rad(angle);view=abs(math.sin(a));facing=1 if math.sin(a)>=0 else -1
    oval(d,(hx,hy+1*scale),34-3*view,35,p["hair"],scale)
    # Profile face shifts toward nose; eyes are projected from the front plane.
    fx=hx+6*scale*math.sin(a)
    oval(d,(fx,hy+3*scale),29-5*view,30,p["skin"],scale)
    if view>.85:
        polygon(d,[(fx+facing*21*scale,hy-4*scale),(fx+facing*30*scale,hy+4*scale),(fx+facing*21*scale,hy+10*scale)],p["skin"],1)
    for side in (-1,1):
        if view>.84 and side==(-1 if facing>0 else 1):continue
        ex=fx+(side*11*math.cos(a)+9*math.sin(a))*scale
        ey=hy+1*scale
        oval(d,(ex,ey),5.3 if view<.84 else 4.2,8,"#fff5e4",scale)
        oval(d,(ex+1.1*math.sin(a)*scale,ey+1*scale),2.6,5,p["iris"],scale,outline=None)
        d.line((ex-5*scale,ey-10*scale,ex+5*scale,ey-11*scale),fill=INK,width=max(1,round(1.4*scale)))
    mx=fx+9*math.sin(a)*scale
    d.arc((mx-5*scale,hy+12*scale,mx+5*scale,hy+19*scale),5,165,fill=INK,width=max(1,round(scale)))
    # Bangs have a deliberate asymmetrical profile, not a frontal image flip.
    fringe=[(-30,-10),(-26,-26),(-13,-34),(12,-33),(29,-22),(31,-8),(13,-15),(6,-6),(-5,-19),(-18,-8),(-21,-17)]
    polygon(d,[(hx+x*scale,hy+y*scale) for x,y in fringe],p["hair"])
    if role=="hero":
        oval(d,(hx-4*math.sin(a)*scale,hy-37*scale),12,15,p["hair"],scale)
        d.line((hx-11*scale,hy-27*scale,hx+10*scale,hy-27*scale),fill=p["accent"],width=round(3*scale))
    else:
        d.line((hx+11*scale,hy-24*scale,hx+27*scale,hy-17*scale),fill=p["accent"],width=round(3*scale))
    if overlay:
        pairs=[("pelvis","lumbar"),("lumbar","chest"),("chest","neck"),("neck","head")]
        for s in ("L","R"):
            pairs.extend([(a+"_"+s,b+"_"+s) for a,b in (("hip","knee"),("knee","ankle"),("shoulder","elbow"),("elbow","wrist"),("wrist","palm"))])
            pairs.extend([("pelvis","hip_"+s),("chest","shoulder_"+s)])
        for a,b in pairs:d.line([J(a),J(b)],fill="#f2ce70",width=2)
        for q in j.values():
            x,y=xy(q);d.ellipse((x-3,y-3,x+3,y+3),fill="#4cbda2",outline="#233f41")
        for f in pose.feet.values():
            if f.anchor:
                x,y=xy(f.anchor);d.ellipse((x-4,y-4,x+4,y+4),fill="#b34c3f")
def hull(points):
    # Convex hull for a projected volume; deterministic and no external mesh library.
    pts=sorted(set(points))
    def cross(o,a,b):return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    lo=[];hi=[]
    for p in pts:
        while len(lo)>=2 and cross(lo[-2],lo[-1],p)<=0:lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi)>=2 and cross(hi[-2],hi[-1],p)<=0:hi.pop()
        hi.append(p)
    return lo[:-1]+hi[:-1]
def frame_at(f,overlay=False):
    im=Image.new("RGB",(W,H),BG);d=ImageDraw.Draw(im)
    d.rectangle((0,FLOOR,W,H),fill="#c8c4b9")
    for x in range(20,W,40):d.line((x,FLOOR,x,FLOOR+8),fill="#a6a298",width=1)
    d.line((0,FLOOR,W,FLOOR),fill="#807d74",width=2);d.line((480,0,480,H),fill="#a6a298",width=1)
    pose=evaluate(f)
    label(d,(240,26),"PROFILE / LIN",19);label(d,(720,26),"THREE-QUARTER / MEI",19)
    draw_character(im,pose,90,"hero",(80,FLOOR),1.65,overlay)
    draw_character(im,pose,52,"girl",(550,FLOOR),1.65,overlay)
    label(d,(480,508),f"RIG V2   |   {pose.phase}   |   FRAME {round(f):03d}",16)
    return im
def encode(path,frames):
    cmd=["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-an","-c:v","libx264","-threads","2","-pix_fmt","yuv420p","-crf","19","-movflags","+faststart",str(path)]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for im in frames:p.stdin.write(im.tobytes())
        p.stdin.close()
        if p.wait()!=0:raise RuntimeError("Motion preview encoder failed")
    finally:
        if p.poll() is None:p.kill();p.wait()
        if p.stdin and not p.stdin.closed:p.stdin.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",required=True);args=ap.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    encode(out/"rig-v2-walk.mp4",(frame_at(f) for f in range(END+1)))
    encode(out/"rig-v2-slow-overlay.mp4",(frame_at(f/2,True) for f in range(2*END+1)))
    sheet=Image.new("RGB",(1440,810),BG)
    for i,f in enumerate((0,18,21,24,27,30,42,78,108)):
        sheet.paste(frame_at(f,True).resize((480,270),Image.Resampling.LANCZOS),((i%3)*480,(i//3)*270))
    sheet.save(out/"rig-v2-pose-sheet.png")
    model=Image.new("RGB",(960,540),BG);d=ImageDraw.Draw(model)
    for i,(angle,role) in enumerate(((0,"hero"),(52,"hero"),(90,"hero"),(0,"girl"),(52,"girl"),(90,"girl"))):
        x=80+i*160
        draw_character(model,evaluate(0),angle,role,(x,415),1.35)
        label(d,(x,455),f"{role.upper()} / {angle} DEG",12)
    model.save(out/"rig-v2-model-sheet.png")
    (out/"review-status.json").write_text(json.dumps({"prototype":True,"build":"see workflow","visual_quality":"not approved","user_approval":False,"old_renderer_replaced":False,"scope":"neutral forward walk start/stop only; directional art and rig overlay","fps":FPS,"frames":END+1},indent=2))
if __name__=="__main__":main()
