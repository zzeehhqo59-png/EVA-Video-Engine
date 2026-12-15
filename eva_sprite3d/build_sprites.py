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
        ramp=n.new("ShaderNodeValToRGB");ramp.color_ramp.interpolation="CONSTANT"
        r=ramp.color_ramp
        r.elements[0].position=0;r.elements[0].color=(*(v*.56 for v in c),1)
        r.elements[1].position=.50;r.elements[1].color=(*(v*.83 for v in c),1)
        r.elements.new(.77).color=(*(min(1,v*1.13+.015) for v in c),1)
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
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28,ring_count=16,location=loc)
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
            i=k*sides+j;j2=k*sides+(j+1)%sides;fs.append((i,j2,j2+sides,i+sides))
    return mesh("Sculpted hair cap",vs,fs,m,p)
def panel(name,start,end,m,p):
    # Split hanfu skirt; layered individual cloth panels, not a solid cone.
    vs=[];fs=[];s=18
    for z,rx,ry in ((.99,.275,.205),(.74,.335,.245),(.52,.397,.275)):
        for j in range(s+1):
            t=start+(end-start)*j/s
            vs.append((rx*cos(t),ry*sin(t),z+.026*cos(t*3)*(1 if z<.6 else 0)))
    for k in range(2):
        for j in range(s):
            a=k*(s+1)+j;fs.append((a,a+1,a+s+2,a+s+1))
    o=mesh(name,vs,fs,m,p)
    mod=o.modifiers.new("Cloth thickness","SOLIDIFY");mod.thickness=.018
    return o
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
              colors["secondary"] if j==0 else colors["primary"],body)
    loft("Wide silk sash",[(.93,.285,.216,0,0),(1.02,.29,.218,0,0)],colors["accent"],body)
    ell("Sash clasp",(0,-.225,.976),(.083,.035,.060),colors["accent"],body)
    strip("Inner collar",[(-.21,-.165,1.46),(-.08,-.226,1.33),(.11,-.227,1.11)],.105,colors["secondary"],body)
    strip("Crossed outer collar",[(.21,-.174,1.46),(.09,-.234,1.31),(-.15,-.237,1.03)],.095,colors["secondary"],body)
    strip("Collar fine trim",[(.245,-.177,1.46),(.116,-.241,1.30),(-.115,-.241,1.03)],.022,colors["accent"],body)
    ell("Round chibi face",(0,-.02,0),(.475,.405,.465 if id=="hero" else .49),colors["skin"],head)
    for side in (-1,1):
        ell("Ear",(side*.451,-.012,-.04),(.084,.08,.115),colors["skin"],head)
        x=side*.184
        # Flattened expressive eyes follow facial curvature.
        ell("Eye outline",(x,-.373,.012),(.131,.052,.159),ink,head,side*.17)
        ell("Eye white",(x,-.401,-.004),(.112,.038,.128),white,head,side*.17)
        ell("Large iris",(x+side*.003,-.431,-.009),(.073,.027,.103),colors["iris"],head,side*.15)
        ell("Pupil",(x,-.452,-.005),(.043,.015,.073),ink,head,side*.15)
        ell("Eye catchlight",(x-.023,-.468,.045),(.023,.011,.032),shine,head)
        ell("Small eye catchlight",(x+.025,-.466,-.047),(.012,.007,.014),shine,head)
        strand("Eyebrow",[(x-side*.105,-.375,.183),(x,-.396,.214),(x+side*.105,-.354,.187)],[.012,.020,.008],colors["hair"],head)
    ell("Tiny nose",(0,-.419,-.12),(.044,.044,.043),colors["skin"],head)
    strand("Small mouth",[(-.058,-.366,-.245),(0,-.386,-.258),(.058,-.366,-.245)],[.008,.013,.008],lip,head)
    hair_cap(colors["hair"],head)
    for j,(x,tip) in enumerate([(-.38,-.32),(-.24,-.05),(-.06,.10),(.14,.30),(.32,.40)]):
        strand("Swept fringe "+str(j),[(x*.65,-.21,.395),(x,-.345,.29),(tip,-.411,.16),(tip+.045,-.383,.08 if j==1 else .15)],
               [.095,.096,.064,.006],colors["hair"],head)
    for side in (-1,1):
        strand("Temple lock",[(side*.38,-.20,.31),(side*.46,-.24,.09),(side*.43,-.20,-.16),(side*.39,-.17,-.25)],
               [.086,.08,.055,.008],colors["hair"],head)
    if id=="hero":
        ell("Topknot",(0,.04,.55),(.19,.175,.195),colors["hair"],head)
        loft("Gold hair ring",[(.447,.156,.145,0,.04),(.49,.17,.15,0,.04)],colors["accent"],head)
    else:
        for j in range(7):
            x=(j-3)*.117
            strand("Long silk hair "+str(j),[(x,.26,.32),(x*1.18,.363,.04),(x*1.18,.295,-.43),(x*1.25,.18,-.75-(.07 if j%2 else 0))],
                   [.111,.11,.105,.009],colors["hair"],head)
        pin=bar("Hairpin",(.22,.035,.43),(.46,.038,.041),colors["accent"],head);pin.rotation_euler.y=-.27
        ell("Hairpin ornament",(.43,.035,.49),(.059,.053,.061),colors["accent"],head)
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
    sc=bpy.context.scene;sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=8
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
