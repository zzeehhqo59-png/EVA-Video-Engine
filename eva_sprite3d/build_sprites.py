"""Original EVA chibi 3D -> high-resolution transparent 2D sprite laboratory.
Run only in Blender 4.x. Not the film renderer; no external character assets.
"""
import bpy, math, json, sys, argparse
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
from math import sin, cos, pi, radians, sqrt
ROOT=Path(__file__).resolve().parents[1]
PROFILES=json.loads((ROOT/"eva_scene"/"characters.json").read_text(encoding="utf8"))["characters"]
SIZE=384
VIEWS={"front":0,"front_three_quarter":45,"right":90,"back":180,"left":270}
ACTIONS={"idle":1,"walk_armed":8,"slash":8}
def srgb(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def rgb(h):return tuple(srgb(int(h[i:i+2],16)/255) for i in (1,3,5))
def mat(name,h,flat=False):
    # Cycles-compatible hard light bands, not an EEVEE-only Shader to RGB.
    m=bpy.data.materials.new(name);m.use_nodes=True;c=rgb(h);m.diffuse_color=(*c,1)
    n=m.node_tree.nodes;n.clear();l=m.node_tree.links
    out=n.new("ShaderNodeOutputMaterial");em=n.new("ShaderNodeEmission")
    if flat:em.inputs["Color"].default_value=(*c,1)
    else:
        geo=n.new("ShaderNodeNewGeometry");dot=n.new("ShaderNodeVectorMath");dot.operation="DOT_PRODUCT"
        dot.inputs[1].default_value=Vector((-.45,-.65,.8)).normalized()
        l.new(geo.outputs["Normal"],dot.inputs[0])
        remap=n.new("ShaderNodeMath");remap.operation="MULTIPLY_ADD";remap.inputs[1].default_value=.5;remap.inputs[2].default_value=.5
        l.new(dot.outputs["Value"],remap.inputs[0])
        ramp=n.new("ShaderNodeValToRGB");ramp.color_ramp.interpolation="LINEAR"
        r=ramp.color_ramp
        r.elements[0].position=0;r.elements[0].color=(*(v*.63 for v in c),1)
        r.elements[1].position=.46;r.elements[1].color=(*(v*.68 for v in c),1)
        r.elements.new(.53).color=(*(v*.94 for v in c),1)
        r.elements.new(.72).color=(*(v*.97 for v in c),1)
        r.elements.new(.81).color=(*(min(1,v*1.08+.012) for v in c),1)
        l.new(remap.outputs[0],ramp.inputs[0]);l.new(ramp.outputs[0],em.inputs["Color"])
    l.new(em.outputs[0],out.inputs["Surface"]);return m
def parent(o,p):
    if p:o.parent=p
    return o
def empty(name):
    o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);return o
def finish(o,name,m,p=None,smooth=True):
    o.name=name;o.data.materials.append(m);parent(o,p)
    if smooth:
        for poly in o.data.polygons:poly.use_smooth=True
    return o
def ell(name,loc,scale,m,p=None,rotation=0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=32,location=loc)
    o=bpy.context.object;o.scale=scale;o.rotation_euler.z=rotation
    return finish(o,name,m,p)
def mesh(name,verts,faces,m,p=None,smooth=True):
    data=bpy.data.meshes.new(name);data.from_pydata(verts,[],faces);data.update()
    o=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(o)
    return finish(o,name,m,p,smooth)
def loft(name,rings,m,p=None,sides=40):
    # Rings (height, radius x, radius y, center x, center y), from low to high.
    vs=[];fs=[]
    for z,rx,ry,x,y in rings:
        vs.extend([(x+rx*cos(2*pi*j/sides),y+ry*sin(2*pi*j/sides),z) for j in range(sides)])
    for k in range(len(rings)-1):
        for j in range(sides):
            a=k*sides+j;b=k*sides+(j+1)%sides;fs.append((a,b,b+sides,a+sides))
    fs.extend([tuple(reversed(range(sides))),tuple((len(rings)-1)*sides+j for j in range(sides))])
    return mesh(name,vs,fs,m,p)
def strip(name,points,width,m,p):
    # Wide, tailored flat ribbon on front of robe.
    vs=[]
    for i,q in enumerate(points):
        a=Vector(points[max(0,i-1)]);b=Vector(points[min(len(points)-1,i+1)])
        t=b-a;n=Vector((t.z,0,-t.x)).normalized()*width/2
        vs.extend([tuple(Vector(q)-n),tuple(Vector(q)+n)])
    return mesh(name,vs,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(len(points)-1)],m,p,False)
def strand(name,points,radii,m,p,sides=12):
    # Tapered sculpted hair lock, no flat painted hair cards.
    # Interpolated centerlines remove polygonal bends in hair and ribbons.
    original=[Vector(p) for p in points];rr=list(radii);points=[];radii=[]
    for k in range(len(original)-1):
        p0=original[max(0,k-1)];p1=original[k];p2=original[k+1];p3=original[min(len(original)-1,k+2)]
        for j in range(5):
            t=j/5;t2=t*t;t3=t2*t
            points.append(tuple(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t2+(-p0+3*p1-3*p2+p3)*t3)))
            radii.append(rr[k]*(1-t)+rr[k+1]*t)
    points.append(tuple(original[-1]));radii.append(rr[-1])
    vs=[];fs=[]
    for i,q in enumerate(points):
        t=(Vector(points[min(i+1,len(points)-1)])-Vector(points[max(0,i-1)])).normalized()
        a=t.cross(Vector((0,1,0)))
        if a.length<.01:a=t.cross(Vector((1,0,0)))
        a.normalize();b=t.cross(a).normalized()
        for j in range(sides):
            ang=2*pi*j/sides;vs.append(tuple(Vector(q)+radii[i]*(a*cos(ang)+b*sin(ang)*.58)))
    for i in range(len(points)-1):
        for j in range(sides):
            k=i*sides+j;k2=i*sides+(j+1)%sides;fs.append((k,k2,k2+sides,k+sides))
    fs.extend([tuple(reversed(range(sides))),tuple((len(points)-1)*sides+j for j in range(sides))])
    return mesh(name,vs,fs,m,p)
def hair_cap(m,p):
    vs=[];fs=[];sides=48;rows=16
    for k in range(rows+1):
        for j in range(sides):
            a=2*pi*j/sides
            # High forehead, fuller sides, low nape.
            limit=1.62+.59*sin(a)
            t=.012+(limit-.012)*k/rows
            vs.append((.515*sin(t)*cos(a),.433*sin(t)*sin(a)+.025,.505*cos(t)+.045))
    for k in range(rows):
        for j in range(sides):
            i=k*sides+j;j2=k*sides+(j+1)%sides;fs.append((i,i+sides,j2+sides,j2))
    return mesh("Sculpted hair cap",vs,fs,m,p)
def panel(name,start,end,m,p,trim=None,length=.52):
    # Split hanfu skirt; layered individual cloth panels, not a solid cone.
    vs=[];fs=[];s=18
    for z,rx,ry in ((.99,.275,.205),(.78,.325,.235),((.99+length)/2,.37,.258),(length,.414,.282)):
        for j in range(s+1):
            t=start+(end-start)*j/s
            vs.append((rx*cos(t),ry*sin(t),z+.026*cos(t*3)*(1 if z<.6 else 0)))
    for k in range(3):
        for j in range(s):
            a=k*(s+1)+j;fs.append((a,a+s+1,a+s+2,a+1))
    o=mesh(name,vs,fs,m,p)
    mod=o.modifiers.new("Cloth thickness","SOLIDIFY");mod.thickness=.012
    if trim:
        hem=[];faces=[]
        for j in range(s+1):
            x,y,z=vs[3*(s+1)+j]
            hem.extend([(x*1.026,y*1.026,z+.006),(x*1.008,y*1.008,z+.034)])
        for j in range(s):
            k=j*2;faces.append((k,k+2,k+3,k+1))
        mesh(name+" woven hem",hem,faces,trim,p,True)
    return o
def face_y(x,z,rz,offset):
    # Features are projected onto the same ellipsoid as the face.
    # No protruding eyeballs, even at a 90-degree profile.
    t=1-(x/.475)**2-(z/rz)**2
    if t<=0:raise ValueError("Feature outside face")
    return -.02-.405*sqrt(t)-offset
def face_patch(name,cx,cz,rx,ry,rz,offset,m,p,tilt=0,almond=False):
    sides=64;rings=8
    verts=[(cx,face_y(cx,cz,rz,offset),cz)]
    for k in range(1,rings+1):
        r=k/rings
        for j in range(sides):
            a=2*pi*j/sides;dx=r*rx*cos(a)
            dz=r*ry*sin(a)
            if almond:dz*=.70+.30*abs(sin(a))
            x=cx+dx;z=cz+dz+tilt*dx
            verts.append((x,face_y(x,z,rz,offset),z))
    faces=[(0,1+j,1+(j+1)%sides) for j in range(sides)]
    for k in range(rings-1):
        for j in range(sides):
            a=1+k*sides+j;b=1+k*sides+(j+1)%sides
            faces.append((a,a+sides,b+sides,b))
    return mesh(name,verts,faces,m,p,True)
def face_line(name,points,rz,depth,radii,m,p):
    points=[(x,face_y(x,z,rz,depth),z) for x,z in points]
    return strand(name,points,radii,m,p)
def axis(az,el):
    a=radians(az);e=radians(el)
    return Vector((sin(a)*cos(e),-cos(a)*cos(e),sin(e)))
def segment(o,a,b):
    a,b=Vector(a),Vector(b);d=b-a
    o.location=a;o.rotation_mode="QUATERNION";o.rotation_quaternion=d.to_track_quat("Z","Y");o.scale.z=d.length
def make_limb(name,rings,m,trim=None):
    o=loft(name,rings,m,sides=24)
    if trim:
        loft(name+" trim",[(.91,rings[-1][1]+.007,rings[-1][2]+.007,0,0),(1.01,rings[-1][1]+.006,rings[-1][2]+.006,0,0)],trim,o,sides=24)
    return o
def bar(name,loc,scale,m,p=None,bevel=.012):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.dimensions=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        q=o.modifiers.new("Soft machined edge","BEVEL");q.width=bevel;q.segments=2
    return finish(o,name,m,p,False)
def build(id):
    pr=PROFILES[id]
    colors={k:mat(k,pr[k]) for k in ("skin","hair","iris","primary","secondary","accent","trousers","boots")}
    ink=mat("Deep ink","#222736",True);white=mat("Warm eye white","#fff4e6",True)
    shine=mat("Eye sparkle","#ffffff",True);lip=mat("Mouth","#97545c",True)
    hairlight=mat("Hair soft highlight","#445666" if id=="hero" else "#58455e")
    steel=mat("Blade steel","#d9edf0");ridge=mat("Blade bevel","#8cb7c6")
    grip=mat("Sword grip","#33434c")
    body=empty("Torso and robe");head=empty("Head")
    loft("Hanfu torso",[(.90,.26,.185,0,0),(1.12,.292,.20,0,0),(1.36,.32,.205,0,0),(1.47,.235,.17,0,0)],colors["primary"],body)
    ell("Neck",(0,0,1.48),(.135,.135,.17),colors["skin"],body)
    for j in range(4):
        panel("Split layered skirt "+str(j),-pi/2+j*pi/2+.055,-pi/2+(j+1)*pi/2-.055,
              colors["secondary"] if j==0 else colors["primary"],body,trim=colors["accent"],length=.46 if id=="girl" else .52)
    loft("Wide silk sash",[(.93,.285,.216,0,0),(1.02,.29,.218,0,0)],colors["accent"],body)
    ell("Sash clasp",(0,-.225,.976),(.083,.035,.060),colors["accent"],body)
    ell("Jade seal",(0,-.260,.976),(.039,.016,.037),mat("Jade","#d5eee0" if id=="hero" else "#f5dfbc"),body)
    # Two silk sash tails follow the front of the layered robe.
    strip("Long sash ribbon",[(.08,-.237,.95),(.12,-.269,.77),(.18,-.296,.58)],.047,colors["accent"],body)
    strip("Short sash ribbon",[(.03,-.241,.95),(-.01,-.267,.82),(-.05,-.286,.68)],.032,colors["secondary"],body)
    strip("Inner collar",[(-.21,-.165,1.46),(-.08,-.226,1.33),(.11,-.227,1.11)],.105,colors["secondary"],body)
    strip("Crossed outer collar",[(.21,-.174,1.46),(.09,-.234,1.31),(-.15,-.237,1.03)],.095,colors["secondary"],body)
    strip("Collar fine trim",[(.245,-.177,1.46),(.116,-.241,1.30),(-.115,-.241,1.03)],.022,colors["accent"],body)
    rz=.465 if id=="hero" else .49
    ell("Round chibi face",(0,-.02,0),(.475,.405,rz),colors["skin"],head)
    iris_top=mat("Deep iris rim","#284956" if id=="hero" else "#58314d",True)
    iris_light=mat("Iris luminous lower arc","#85c5c7" if id=="hero" else "#dc9caf",True)
    iris_mid=mat("Iris warm color","#4b8795" if id=="hero" else "#9a6489",True)
    for side in (-1,1):
        ell("Ear",(side*.448,-.004,-.055),(.063,.058,.092),colors["skin"],head)
        x=side*.181;z=.008;tilt=side*(.12 if id=="girl" else .055)
        # Anime almond eyes: thin curved upper lash, pale sclera, colored iris.
        # Every layer sits within 0.014 world units of the face surface.
        face_patch("Eye lash silhouette",x,z,.143,.129 if id=="girl" else .117,rz,.004,ink,head,tilt,True)
        face_patch("Eye white",x,z-.013,.126,.103 if id=="girl" else .094,rz,.006,white,head,tilt,True)
        face_patch("Iris rim",x,z-.004,.080,.096 if id=="girl" else .087,rz,.008,iris_top,head)
        face_patch("Iris color",x,z-.010,.068,.079,rz,.0095,iris_mid,head)
        face_patch("Iris lower glow",x,z-.048,.052,.031,rz,.011,iris_light,head)
        face_patch("Pupil",x,z+.012,.037,.060,rz,.012,ink,head)
        face_patch("Large catchlight",x-.024,z+.043,.024,.023,rz,.013,shine,head)
        face_patch("Small catchlight",x+.030,z-.038,.010,.012,rz,.0135,shine,head)
        face_line("Upper eyelash",[(x-.134,z+tilt*(-.134)),(x-.08,z+.095),(x,z+.123 if id=="girl" else z+.112),(x+.08,z+.10),(x+.138,z+tilt*.138)],rz,.008,[.003,.009,.011,.007,.002],ink,head)
        face_line("Gentle brow",[(x-.10,.176),(x-.045,.202),(x+.025,.203),(x+.103,.179)],rz,.005,[.006,.011,.010,.003],colors["hair"],head)
        # Tiny cheek strokes rather than large solid stickers.
        blush=mat("Cheek tone","#dc9c91" if id=="girl" else "#dda58a",True)
        for j in (-1,0,1):
            xx=side*.269+j*.025
            face_line("Cheek blush",[(xx-.009,-.153),(xx+.008,-.173)],rz,.003,[.003,.002],blush,head)
    ell("Tiny nose",(0,face_y(0,-.122,rz,-.012),-.122),(.025,.029,.027),colors["skin"],head)
    face_line("Soft smile",[(-.054,-.235),(-.023,-.248),(.018,-.247),(.052,-.233)],rz,.005,[.003,.007,.007,.002],lip,head)
    hair_cap(colors["hair"],head)
    # Different fringe silhouettes for each character, softly curved taper.
    locks=[(-.36,-.34),(-.24,-.19),(-.10,.015),(.07,.17),(.24,.34)] if id=="hero" else [(-.36,-.40),(-.21,-.27),(-.05,-.12),(.12,.25),(.29,.42)]
    for j,(x,tip) in enumerate(locks):
        endz=.126 if j in (0,4) else .204 if id=="hero" else .176
        strand("Sculpted swept fringe "+str(j),[(x*.60,-.19,.426),(x,-.313,.355),(tip*.92,-.402,.246),(tip,-.384,endz)],
               [.102,.106,.067,.003],colors["hair"],head,20)
        strand("Hair ribbon highlight "+str(j),[(x*.68,-.270,.425),(x*.96,-.385,.345),(tip*.92,-.439,.260)],
               [.006,.018,.002],hairlight,head,12)
    for side in (-1,1):
        strand("Temple lock",[(side*.35,-.19,.34),(side*.454,-.232,.12),(side*.441,-.20,-.08),(side*.395,-.145,-.26 if id=="hero" else -.35)],
               [.092,.084,.050,.003],colors["hair"],head,20)
    if id=="hero":
        ell("Tied topknot",(0,.045,.55),(.177,.155,.183),colors["hair"],head)
        loft("Gold hair ring",[(.445,.155,.14,0,.045),(.483,.166,.145,0,.045)],colors["accent"],head)
        strand("Topknot sweep",[(-.09,-.065,.625),(-.03,-.092,.683),(.055,-.06,.704)],[.003,.018,.002],hairlight,head)
    else:
        # Flowing, rounded locks instead of uniform pointed strips.
        for j in range(7):
            x=(j-3)*.112;end=-.72-.055*(3-abs(j-3))
            strand("Long silk hair "+str(j),[(x,.26,.32),(x*1.17,.37,.04),(x*1.14,.35,-.31),(x*1.28,.25,end+.17),(x*1.43,.18,end)],
                   [.115,.112,.101,.075,.004],colors["hair"],head,20)
        for side in (-1,1):
            strand("Face framing long hair",[(side*.39,.025,.28),(side*.47,-.04,.02),(side*.43,-.07,-.29),(side*.36,-.045,-.55)],
                   [.081,.079,.061,.003],colors["hair"],head,20)
        pin=bar("Hairpin",(.22,.035,.43),(.46,.029,.032),colors["accent"],head);pin.rotation_euler.y=-.27
        ell("Hairpin center",(.435,.034,.49),(.046,.035,.047),colors["accent"],head)
        petal=mat("Plum flower","#f2b9c5")
        for k in range(5):
            t=2*pi*k/5;ell("Plum flower petal",(.435+.049*cos(t),.026,.49+.049*sin(t)),(.035,.023,.035),petal,head)
        for k in range(3):
            strand("Hairpin pendant",[(.448+.019*k,.008,.46),(.45+.019*k,-.013,.36),(.434+.019*k,-.018,.29-.025*k)],[.004,.004,.003],colors["accent"],head)
            ell("Pearl",(.434+.019*k,-.018,.29-.025*k),(.018,.016,.024),white,head)
    arms={};legs={}
    for sign in (-1,1):
        upper=make_limb("Upper robe sleeve",[(0,.136,.119,0,0),(.28,.145,.124,0,0),(1,.113,.102,0,0)],colors["primary"])
        fore=make_limb("Flowing fore sleeve",[(0,.118,.105,0,0),(.65,.15,.13,0,0),(1,.143,.126,0,0)],colors["secondary"],colors["accent"])
        hand=ell("Hand",(0,0,0),(.085,.079,.099),colors["skin"])
        arms[sign]=(upper,fore,hand)
        thigh=make_limb("Trouser thigh",[(0,.118,.113,0,0),(1,.104,.101,0,0)],colors["trousers"])
        shin=make_limb("Trouser shin",[(0,.105,.1,0,0),(1,.086,.085,0,0)],colors["trousers"])
        boot=ell("Cloth boot",(0,0,0),(.115,.168,.103),colors["boots"])
        legs[sign]=(thigh,shin,boot)
    sword=empty("Sword rigidly attached to right hand")
    # Local +Z from grip through blade. Actual pivot is the center of the grip.
    bar("Wrapped grip",(0,0,0),(.073,.07,.22),grip,sword)
    bar("Gold crossguard",(0,0,.12),(.25,.085,.044),colors["accent"],sword)
    ell("Pommel",(0,0,-.13),(.057,.05,.036),colors["accent"],sword)
    verts=[(-.067,0,.145),(0,-.026,.145),(.067,0,.145),(0,.026,.145),
           (-.054,0,.86),(0,-.022,.86),(.054,0,.86),(0,.022,.86),(0,0,1.03)]
    blade=mesh("Forged jian blade",verts,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,8),(5,6,8),(6,7,8),(7,4,8),(3,2,1,0)],steel,sword,False)
    blade.data.materials.append(ridge)
    for i,poly in enumerate(blade.data.polygons):poly.material_index=i%2
    return body,head,arms,legs,sword
# Arm poses are azimuth/elevation for upper arm, forearm and blade.
IDLE=(72,-65,8,-37,22,-27)
SWING=[
IDLE,(100,-35,135,20,140,55),(120,5,145,35,155,65),
(75,18,65,15,75,12),(22,8,-12,3,0,-5),
(-30,-9,-65,-12,-74,-18),(-50,-34,-77,-38,-88,-32),IDLE]
def leg_pose(hip,ankle):
    # Equal-length analytical two-link knee; feet remain independent targets.
    a,b=Vector(hip),Vector(ankle);delta=b-a;d=delta.length;L=.40
    if not .03<d<2*L:raise ValueError("Leg unreachable: "+str(d))
    u=delta.normalized();perp=Vector((0,-1,0));perp=(perp-u*perp.dot(u)).normalized()
    return (a+b)/2+perp*sqrt(L*L-d*d/4)
def pose(model,action,i):
    body,head,arms,legs,sword=model
    phase=i/8
    bob=.023*(1-cos(4*pi*phase)) if action=="walk_armed" else 0
    if action=="slash":bob=[0,-.035,-.065,-.045,-.045,-.02,0,0][i]
    body.location=(0,0,bob);body.rotation_euler=(0,0,radians([0,8,18,8,-15,-23,-9,0][i] if action=="slash" else 0))
    head.location=(0,-.015,1.94+bob);head.rotation_euler=(0,0,body.rotation_euler.z*.36)
    # Update world matrix for body-space shoulder anchors.
    bpy.context.view_layer.update()
    feet=[]
    for sign in (-1,1):
        hip=Vector((sign*.151,0,.81+bob));y=0.;lift=0.
        if action=="walk_armed":
            p=(phase+(0 if sign==1 else .5))%1
            if p<.5:y=-.16+.64*p
            else:
                t=(p-.5)*2;y=.16-.32*t;lift=.14*sin(pi*t)
        elif action=="slash":
            y=sign*.075*sin(pi*i/7)
        ankle=Vector((sign*.151,y,.104+lift))
        knee=leg_pose(hip,ankle);upper,lower,boot=legs[sign]
        segment(upper,hip,knee);segment(lower,knee,ankle);boot.location=ankle+Vector((0,-.052,0))
        feet.append({"side":sign,"xyz":list(ankle),"ground_contact":lift<.001})
    a=SWING[i] if action=="slash" else IDLE
    for sign in (-1,1):
        shoulder=body.matrix_world@Vector((sign*.291,0,1.365))
        if sign==1:
            ua,ue,fa,fe,sa,se=a
            if action=="walk_armed":ue+=8*sin(2*pi*phase);fe+=8*sin(2*pi*phase)
        else:
            ua,ue,fa,fe=-75,-68,-8,-53
            if action=="walk_armed":ua+=18*sin(2*pi*phase);fe+=15*sin(2*pi*phase)
            if action=="slash":ua-=20*sin(pi*i/7);fe+=25*sin(pi*i/7)
        elbow=shoulder+axis(ua,ue)*.315;wrist=elbow+axis(fa,fe)*.29
        upper,fore,hand=arms[sign];segment(upper,shoulder,elbow);segment(fore,elbow,wrist);hand.location=wrist
        if sign==1:
            sword.location=wrist;sword.rotation_mode="QUATERNION";sword.rotation_quaternion=axis(sa,se).to_track_quat("Z","Y")
    bpy.context.view_layer.update()
    return feet
def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene;sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=16
    sc.cycles.use_denoising=False
    sc.render.threads_mode="FIXED";sc.render.threads=4
    sc.render.resolution_x=SIZE;sc.render.resolution_y=SIZE;sc.render.resolution_percentage=100
    sc.render.film_transparent=True;sc.render.image_settings.file_format="PNG"
    sc.render.image_settings.color_mode="RGBA";sc.render.image_settings.color_depth="8"
    sc.view_settings.view_transform="Standard";sc.view_settings.look="None"
    sc.render.use_file_extension=True
    bpy.ops.object.camera_add();cam=bpy.context.object;cam.data.type="ORTHO";cam.data.ortho_scale=3.72;sc.camera=cam
    return sc,cam
def camera(cam,angle):
    a=radians(angle);target=Vector((0,0,1.34));cam.location=target+Vector((sin(a)*8,-cos(a)*8,1.65))
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    bpy.context.view_layer.update()
def project(sc,cam,p):
    v=world_to_camera_view(sc,cam,Vector(p))
    return [round(v.x*SIZE,3),round((1-v.y)*SIZE,3)]
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",required=True);ap.add_argument("--role",choices=("hero","girl"),required=True)
    args=ap.parse_args(sys.argv[sys.argv.index("--")+1:]);out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True)
    sc,cam=setup();model=build(args.role);pose(model,"idle",0);camera(cam,0)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(args.role+".blend")),compress=True)
    # Actual face close-ups at a common fixed scale for visual review.
    for view,angle in (("front",0),("three_quarter",45),("profile",90)):
        pose(model,"idle",0)
        target=Vector((0,0,1.96));a=radians(angle)
        cam.location=target+Vector((sin(a)*8,-cos(a)*8,.35))
        cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
        cam.data.ortho_scale=1.65
        sc.render.resolution_x=512;sc.render.resolution_y=512
        sc.render.filepath=str(out/(args.role+"-face-"+view+".png"))
        bpy.ops.render.render(write_still=True)
    sc.render.resolution_x=SIZE;sc.render.resolution_y=SIZE;cam.data.ortho_scale=3.72
    records=[]
    for view,angle in VIEWS.items():
        camera(cam,angle)
        for action,n in ACTIONS.items():
            for i in range(n):
                feet=pose(model,action,i);name=f"{args.role}/{view}/{action}/{i:02d}.png"
                path=out/name;path.parent.mkdir(parents=True,exist_ok=True);sc.render.filepath=str(path)
                bpy.ops.render.render(write_still=True)
                sword=model[-1];origin=project(sc,cam,(0,0,0));hand=project(sc,cam,sword.location)
                tip=project(sc,cam,sword.matrix_world@Vector((0,0,1.03)))
                records.append({"file":name,"view":view,"action":action,"frame":i,"duration_ms":125 if action=="walk_armed" else 90 if action=="slash" else 1000,"anchor":origin,"right_hand":hand,"blade_tip":tip,"feet":feet})
                print("SPRITE",args.role,view,action,i,flush=True)
    (out/(args.role+".json")).write_text(json.dumps({"role":args.role,"frame_size":[SIZE,SIZE],"blender_version":bpy.app.version_string,"walk_distance_world_per_cycle":.64,"frames":records},indent=2),encoding="utf8")
if __name__=="__main__":main()
