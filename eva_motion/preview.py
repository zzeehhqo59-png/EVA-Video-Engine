"""Motion review renderer: no camera cuts, lighting, magic, or dialogue.
Uses the actual EVA head, face, hair and costume artwork, not redesigned characters.
"""
import argparse,json,math,subprocess,sys
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
if __package__:
    from .rig import evaluate,project,yaw,add,sub,mul,unit,END,FPS,rad
else:
    from rig import evaluate,project,yaw,add,sub,mul,unit,END,FPS,rad

W,H=960,540
INK="#303744";BG="#e7e2d8";FLOOR=452
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"eva_scene"))
from character_builder import profile,head,clothes,back_hair,accessories
from acting import draw_face,EMOTIONS
from environment import LOCATIONS,render_location
from camera import Camera

@lru_cache(maxsize=256)
def art_layer(role,part,gaze=0,expression=None,eyelid=1.,mouth=0,angle=0):
    """Original art layers, with restrained hand-drawn-looking embellishments.
    Front neutral source layer remains available for style comparison.
    """
    p=profile(role);im=Image.new("RGBA",(250,300));d=ImageDraw.Draw(im)
    if part=="head":
        head(d,p)
        # Hair sheen follows the existing fringe silhouette; no new hairstyle.
        if p.hair_style in ("topknot","long"):
            d.line([(64,65),(82,47),(108,42),(132,44)],fill=lighten(p.hair,.15),width=5,joint="curve")
            d.line([(69,67),(86,53),(103,49)],fill=lighten(p.hair,.30),width=2,joint="curve")
            d.line([(145,45),(163,49),(177,58)],fill=lighten(p.hair,.12),width=3,joint="curve")
            if p.hair_style=="topknot":
                d.arc((111,13,141,43),185,285,fill=lighten(p.hair,.22),width=3)
        # Keep the original facial features and expressions. Subtle directional
        # shift/compression of the expression layer, not a horizontally flipped face.
        face=Image.new("RGBA",im.size)
        draw_face(ImageDraw.Draw(face),role,expression or EMOTIONS["neutral"],gaze,eyelid,mouth,INK,iris=p.iris,skin=p.skin)
        if angle:
            v=math.sin(rad(angle));sx=1-.19*abs(v);offset=11*v
            face=face.transform(face.size,Image.Transform.AFFINE,(1/sx,0,125-(125+offset)/sx,0,1,0),resample=Image.Resampling.BICUBIC)
        im.alpha_composite(face)
        accessories(ImageDraw.Draw(im),p)
    elif part=="robe":
        clothes(d,p)
        if p.costume=="robe":
            # Tonal fold panel + seam trim, contained inside original silhouette.
            w=44 if p.build=="slim" else 50
            d.polygon([(95,183),(109,201),(96,231),(125-w+6,233)],fill=dark(p.primary,.86))
            d.line([(103,169),(128,190),(151,169)],fill=lighten(p.secondary,.22),width=3,joint="curve")
            d.line([(92,220),(125-w+6,233),(111,238)],fill=lighten(p.primary,.22),width=2,joint="curve")
            d.line([(156,220),(125+w-6,233),(139,238)],fill=dark(p.primary,.72),width=2,joint="curve")
            d.line((94,207,156,207),fill=lighten(p.accent,.35),width=2)
            d.rounded_rectangle((118,205,132,217),radius=3,fill=p.accent,outline=INK,width=2)
            d.line((122,208,128,208),fill=lighten(p.accent,.42),width=2)
    elif part=="back_hair":
        back_hair(d,p)
        if p.hair_style=="long":
            d.line([(57,127),(57,181),(69,204)],fill=lighten(p.hair,.15),width=3,joint="curve")
            d.line([(189,132),(192,183),(180,207)],fill=lighten(p.hair,.13),width=3,joint="curve")
    else:raise ValueError("Unknown part")
    return im

def lighten(c,f):
    return tuple(round(int(c[i:i+2],16)+(255-int(c[i:i+2],16))*f) for i in (1,3,5))
def paint_part(im,art,source_anchor,target,scale,width_ratio=1.,shear=0.):
    # Retain the original line work and silhouette; only transform the layer.
    bbox=art.getbbox()
    if not bbox:return
    x0,y0,x1,y1=bbox;ax,ay=source_anchor;tx,ty=target
    sx=scale*width_ratio;sy=scale
    def transform(x,y):return (tx+(x-ax)*sx+(ay-y)*shear,ty+(y-ay)*sy)
    corners=[transform(x,y) for x in (x0,x1) for y in (y0,y1)]
    l=math.floor(min(x for x,y in corners))-2;r=math.ceil(max(x for x,y in corners))+2
    t=math.floor(min(y for x,y in corners))-2;b=math.ceil(max(y for x,y in corners))+2
    # Inverse affine map into original 250x300 source coordinates.
    layer=art.transform((r-l,b-t),Image.Transform.AFFINE,(1/sx,shear/(sx*sy),ax+(l-tx)/sx+(t-ty)*shear/(sx*sy),0,1/sy,ay+(t-ty)/sy),resample=Image.Resampling.BICUBIC)
    if im.mode=='RGBA':im.alpha_composite(layer,(l,t))
    else:im.paste(layer,(l,t),layer)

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
def draw_character(im,pose,angle,role,origin,scale=1.,overlay=False,*,arms=None,expression=None,gaze=None,eyelid=1.,mouth=0):
    p=profile(role);j=pose.joints;d=ImageDraw.Draw(im)
    def proj(v):
        x,y,z=project(v,angle);return (origin[0]+x*scale,origin[1]+y*scale,z)
    def xy(v):return proj(v)[:2]
    def J(k):return xy(j[k])
    def depth(k):return proj(j[k])[2]
    near=max(("L","R"),key=lambda s:depth("shoulder_"+s));far="R" if near=="L" else "L"
    def leg(s):
        f=pose.feet[-1 if s=="L" else 1];shade=p.trousers if s==near else dark(p.trousers)
        # Compact original chibi leg width, no lengthening of the visible leg.
        contour(d,[J("hip_"+s),J("knee_"+s),J("ankle_"+s)],[10,8,7],shade,scale)
        side=8.0
        corners=[]
        for v in (f.heel,f.ball,f.toe,add(f.ankle,(0,3,0))):
            corners.extend([xy(add(v,(-side,0,0))),xy(add(v,(side,0,0)))])
        polygon(d,hull(corners),p.boots if s==near else dark(p.boots),max(1,round(2*scale)))
        d.line([xy(f.heel),xy(f.ball),xy(f.toe)],fill="#74858a",width=max(1,round(2*scale)))
    def arm(s):
        col=p.primary if s==near else dark(p.primary)
        shoulder,elbow,wrist,palm=arms[s] if arms and s in arms else [J(k+"_"+s) for k in ("shoulder","elbow","wrist","palm")]
        # A single connected wide sleeve; cuff is perpendicular to the forearm.
        contour(d,[shoulder,elbow,wrist],[12,13,10],col,scale)
        dx,dy=wrist[0]-elbow[0],wrist[1]-elbow[1];n=max(.001,math.hypot(dx,dy))
        ux,uy=dx/n,dy/n;nx,ny=-uy,ux
        cuff=[(wrist[0]+nx*i*10*scale-ux*k*scale,wrist[1]+ny*i*10*scale-uy*k*scale) for i,k in ((-1,0),(1,0),(1,6),(-1,6))]
        polygon(d,cuff,p.accent,max(1,round(2*scale)))
        oval(d,palm,8,8,p.skin,scale)
        d.line([(palm[0]-2*scale,palm[1]+3*scale),(palm[0]+3*scale,palm[1]+4*scale)],fill=dark(p.skin,.83),width=max(1,round(scale)))
    # Original long hair behind the body. The same head and clothes pixels
    # are used, with only modest perspective compression for the walk view.
    hx,hy=J("head");px,py=J("pelvis");cx,cy=J("chest")
    view=abs(math.sin(rad(angle)))
    width=1.-.09*view
    gaze=round(3*math.sin(rad(angle))) if gaze is None else gaze
    paint_part(im,art_layer(role,"back_hair"),(125,120),(hx,hy),scale,width)
    leg(far);leg(near);arm(far)
    # Original belt anchor and torso, small shear follows chest vs pelvis.
    shear=max(-.12*scale,min(.12*scale,(cx-px)/52))
    paint_part(im,art_layer(role,"robe"),(125,213),(px,py-11*scale),scale,1.-.13*view,shear)
    arm(near)
    paint_part(im,art_layer(role,"head",gaze,expression,eyelid,mouth,round(angle/5)*5),(125,120),(hx,hy),scale,width)
    d=ImageDraw.Draw(im)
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
    label(d,(240,26),"LIN / ORIGINAL CHIBI",19);label(d,(720,26),"MEI / ORIGINAL CHIBI",19)
    draw_character(im,pose,58,"hero",(132,FLOOR),1.18,overlay)
    draw_character(im,pose,42,"girl",(615,FLOOR),1.18,overlay)
    label(d,(480,508),f"RIG V2.1   |   {pose.phase}   |   FRAME {round(f):03d}",16)
    return im
def courtyard_at(f):
    im=render_location(LOCATIONS["sect_day"],Camera(640,360,1.),f/FPS)
    draw_character(im,evaluate(f),58,"hero",(310,527),1.)
    draw_character(im,evaluate(0),-42,"girl",(830,527),1.)
    return im

def encode(path,frames,width=W,height=H):
    cmd=["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{width}x{height}","-r",str(FPS),"-i","-","-an","-c:v","libx264","-threads","2","-pix_fmt","yuv420p","-crf","19","-movflags","+faststart",str(path)]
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
    encode(out/"rig-v2-courtyard.mp4",(courtyard_at(f) for f in range(END+1)),1280,720)
    sheet=Image.new("RGB",(1440,810),BG)
    for i,f in enumerate((0,18,21,24,27,30,42,78,108)):
        sheet.paste(frame_at(f,True).resize((480,270),Image.Resampling.LANCZOS),((i%3)*480,(i//3)*270))
    sheet.save(out/"rig-v2-pose-sheet.png")
    model=Image.new("RGB",(960,540),BG);d=ImageDraw.Draw(model)
    for i,(angle,role) in enumerate(((0,"hero"),(42,"hero"),(58,"hero"),(0,"girl"),(42,"girl"),(58,"girl"))):
        x=80+i*160
        draw_character(model,evaluate(0),angle,role,(x,415),.86)
        label(d,(x,455),f"{role.upper()} / {angle} DEG",12)
    model.save(out/"rig-v2-model-sheet.png")
    (out/"review-status.json").write_text(json.dumps({"prototype":True,"build":"see workflow","visual_quality":"not approved","user_approval":False,"old_renderer_replaced":False,"scope":"neutral forward walk start/stop only; original EVA art with modest angled projection; courtyard visual test, not full scene","fps":FPS,"frames":END+1},indent=2))
if __name__=="__main__":main()
