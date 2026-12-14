"""Reusable 2D locations. Depth layers move relative to the camera;
the ground, actor anchors and inventory stay in a common world space.
All graphics are original procedural geometry with deterministic seeds.
"""
import json,math,random,re
from pathlib import Path
from dataclasses import dataclass
from functools import lru_cache
from PIL import Image,ImageDraw
from camera import Camera

W,H=1280,720
MARGIN=320
KINDS={"courtyard","mountain","forest","village","city","interior"}
TIMES={
 "dawn":("#627b9a","#f2c5a3","#84958c","#697c79"),
 "day":("#5d91b0","#e6d9b5","#91a69a","#6d8b80"),
 "dusk":("#615779","#e6a583","#847c91","#635f76"),
 "night":("#17263d","#435674","#46556a","#3b4e60"),
}
WEATHER={"clear","mist","rain","snow"}
@dataclass(frozen=True)
class Environment:
    id:str
    kind:str
    time:str
    weather:str
    seed:int

def parse(raw):
    if not isinstance(raw,dict) or raw.get("version")!=1 or not isinstance(raw.get("locations"),dict) or not raw["locations"]:
        raise ValueError("Invalid environment manifest")
    out={}
    for id,data in raw["locations"].items():
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}",id) or not isinstance(data,dict) or set(data)!={"kind","time","weather","seed"}:
            raise ValueError("Invalid environment definition")
        if data["kind"] not in KINDS or data["time"] not in TIMES or data["weather"] not in WEATHER or type(data["seed"]) is not int:
            raise ValueError("Invalid environment settings")
        if data["kind"]=="interior" and data["weather"]!="clear":
            raise ValueError("Indoor weather is not supported")
        out[id]=Environment(id,**data)
    return out
LOCATIONS=parse(json.loads(Path(__file__).with_name("environments.json").read_text(encoding="utf8")))

class EnvironmentTimeline:
    def __init__(self,raw,beats):
        if raw.get("version")!=1 or not isinstance(raw.get("scenes"),dict):raise ValueError("Invalid environment cues")
        if set(raw["scenes"])!=set(beats):raise ValueError("Every beat needs an environment")
        self.scenes={}
        for beat,id in raw["scenes"].items():
            if id not in LOCATIONS:raise ValueError("Unknown environment "+str(id))
            self.scenes[beat]=LOCATIONS[id]
    def at(self,beat):return self.scenes[beat]

def rgb(s):return tuple(int(s[i:i+2],16) for i in (1,3,5))
def tint(c,amount):
    return tuple(max(0,min(255,round(v*amount))) for v in rgb(c))
def poly(d,pts,fill,ink=None,width=2):
    d.polygon(pts,fill=fill)
    if ink:d.line([*pts,pts[0]],fill=ink,width=width,joint="curve")
def gradient(top,bottom):
    im=Image.new("RGB",(W,H));d=ImageDraw.Draw(im);a,b=rgb(top),rgb(bottom)
    for y in range(H):
        u=y/(H-1);d.line((0,y,W,y),fill=tuple(round(x+(z-x)*u) for x,z in zip(a,b)))
    return im
def layer():return Image.new("RGBA",(W+2*MARGIN,H))
def mountains(d,seed,base,amp,color):
    r=random.Random(seed);phase=r.random()*6
    pts=[(0,H),(0,base)]+[(x,base-amp*(.55+.24*math.sin(x/108+phase)+.18*math.sin(x/43+phase*2))) for x in range(0,W+2*MARGIN+21,20)]+[(W+2*MARGIN,H)]
    d.polygon(pts,fill=color)
def tree(d,x,y,s,kind,shade):
    trunk=tint("#615343",shade);leaf=tint("#476e58",shade);light=tint("#71936a",shade)
    d.polygon([(x-8*s,y),(x-5*s,y-120*s),(x+7*s,y-120*s),(x+11*s,y)],fill=trunk)
    if kind=="pine":
        for i in range(3):
            yy=y-(65+i*34)*s;ww=(44-i*9)*s
            poly(d,[(x,yy-65*s),(x-ww,yy+10*s),(x+ww,yy+10*s)],leaf)
    else:
        for dx,dy,r in [(-30,-110,38),(26,-122,44),(0,-157,47),(0,-96,42)]:
            d.ellipse((x+(dx-r)*s,y+(dy-r)*s,x+(dx+r)*s,y+(dy+r)*s),fill=leaf)
        d.ellipse((x-35*s,y-174*s,x+8*s,y-133*s),fill=light)
def house(d,x,y,s,shade,urban=False):
    wall=tint("#c6b28e",shade);roof=tint("#605361",shade);ink=tint("#3b4145",shade)
    if urban:
        d.rectangle((x-48*s,y-175*s,x+48*s,y),fill=wall,outline=ink,width=2)
        for j in range(4):
            for i in range(3):
                xx=x+(-29+i*29)*s;yy=y+(-151+j*38)*s
                d.rectangle((xx-8*s,yy-12*s,xx+8*s,yy+12*s),fill="#d9bd80" if shade<.7 and (i+j)%3==0 else "#536f83",outline=ink)
    else:
        d.rectangle((x-55*s,y-77*s,x+55*s,y),fill=wall,outline=ink,width=2)
        poly(d,[(x-70*s,y-77*s),(x,y-130*s),(x+70*s,y-77*s)],roof,ink,3)
        d.rectangle((x-12*s,y-43*s,x+12*s,y),fill=ink)
        for dx in (-35,35):d.rectangle((x+(dx-9)*s,y-51*s,x+(dx+9)*s,y-30*s),fill="#cfbd87",outline=ink)
@lru_cache(maxsize=16)
def static_layers(env):
    top,bottom,far_color,mid_color=TIMES[env.time];shade={"day":1.,"dawn":.9,"dusk":.8,"night":.53}[env.time]
    sky=gradient(top,bottom);d=ImageDraw.Draw(sky);r=random.Random(env.seed)
    if env.kind!="interior":
        if env.time=="night":
            for _ in range(45):
                x,y=r.randrange(W),r.randrange(25,260);d.ellipse((x,y,x+2,y+2),fill="#c5d2df")
            d.ellipse((980,57,1046,123),fill="#e0dfc6");d.ellipse((999,49,1060,111),fill=top)
        else:
            yy=75 if env.time=="day" else 169
            d.ellipse((976,yy,1060,yy+84),fill="#f7dfae")
    far=layer();fd=ImageDraw.Draw(far);mid=layer();md=ImageDraw.Draw(mid)
    if env.kind=="interior":
        for x in range(0,W+2*MARGIN,140):
            md.rectangle((x,70,x+137,460),fill=tint("#b59a78",shade),outline=tint("#76624e",shade),width=3)
        for x in (MARGIN+240,MARGIN+640,MARGIN+1040):
            md.rounded_rectangle((x-84,112,x+84,330),radius=10,fill=tint("#7298a7",shade),outline=tint("#4a3e36",shade),width=9)
            for yy in (180,248):md.line((x-80,yy,x+80,yy),fill=tint("#5a493b",shade),width=5)
            md.line((x,115,x,327),fill=tint("#5a493b",shade),width=5)
        md.rectangle((0,35,W+2*MARGIN,70),fill=tint("#644f40",shade))
        md.rectangle((0,430,W+2*MARGIN,460),fill=tint("#705847",shade))
    else:
        mountains(fd,env.seed,345,125,far_color);mountains(fd,env.seed+1,412,130,mid_color)
        if env.kind=="courtyard":
            x=MARGIN+640
            md.rectangle((x-130,240,x+130,470),fill=tint("#d6c09d",shade),outline="#4b5350",width=4)
            for y,ww in ((240,390),(305,345)):
                poly(md,[(x-ww//2,y+32),(x-110,y-18),(x-70,y-33),(x+70,y-33),(x+110,y-18),(x+ww//2,y+32),(x,y+13)],tint("#344a50",shade),"#26363c",3)
            md.rectangle((x-45,347,x+45,470),fill=tint("#503a36",shade))
            for dx in (-110,110):md.rectangle((x+dx-8,331,x+dx+8,470),fill=tint("#914f46",shade))
        elif env.kind in ("forest","mountain"):
            for x in range(30,W+2*MARGIN,94):
                tree(md,x+r.randint(-20,20),r.randint(426,466),r.uniform(.65,1.25),"pine" if env.kind=="mountain" else "oak",shade)
        else:
            for x in range(25,W+2*MARGIN,115 if env.kind=="city" else 155):
                house(md,x+r.randint(-12,12),r.randint(435,468),r.uniform(.8,1.35),shade,env.kind=="city")
    ground=Image.new("RGBA",(W,H));gd=ImageDraw.Draw(ground)
    base={"courtyard":"#9ca49b","mountain":"#8a9986","forest":"#7c946f","village":"#b7a184","city":"#82919b","interior":"#9c8063"}[env.kind]
    if env.weather=="snow":base="#c2d3d9"
    gd.rectangle((0,460,W,H),fill=tint(base,shade))
    if env.kind in ("courtyard","city","interior"):
        grout=tint("#697c79" if env.kind!="interior" else "#6b5140",shade)
        for x in range(-400,1800,125):gd.line((640+(x-640)*.23,460,x,720),fill=grout,width=2)
        for y in (476,500,535,580,635,705):gd.line((0,y,W,y),fill=grout,width=2)
        if env.kind=="courtyard":
            gd.ellipse((310,478,970,645),outline=tint("#e7cf91",shade),width=4)
    else:
        for _ in range(135):
            x,y=r.randrange(W),r.randrange(468,H)
            gd.line((x,y,x+r.randrange(3,15),y-2),fill=tint("#647e61" if env.kind=="forest" else "#8f917a",shade),width=1)
    fore=Image.new("RGBA",(W,H));fr=ImageDraw.Draw(fore)
    # Leave the central actor blocking region unobstructed.
    if env.kind in ("forest","mountain"):
        for x in (18,1262):tree(fr,x,680,1.55,"pine" if env.kind=="mountain" else "oak",shade*.85)
    elif env.kind=="courtyard":
        for x in (90,1185):
            fr.rectangle((x-6,250,x+6,480),fill=tint("#534b43",shade))
            fr.line((x-36,270,x+36,270),fill=tint("#534b43",shade),width=5)
            for dx in (-27,27):
                fr.rounded_rectangle((x+dx-15,274,x+dx+15,318),radius=9,fill=tint("#ad5548",shade),outline="#e3b276",width=2)
    elif env.kind=="interior":
        for x in (22,1258):fr.rectangle((x-22,65,x+22,475),fill=tint("#64503d",shade),outline="#4e4136",width=3)
    return sky,far,mid,ground,fore

def depth_offset(cam,depth):
    # Shift distant art toward the camera, reducing apparent travel.
    return round((cam.x-W/2)*(1-depth))
def paint_back(env,cam):
    sky,far,mid,ground,_=static_layers(env);im=sky.copy()
    for image,depth in ((far,.20),(mid,.58 if env.kind!="interior" else .9)):
        off=depth_offset(cam,depth)
        im.paste(image,(-MARGIN+off,0),image)
    im.paste(ground,(0,0),ground)
    return im
def paint_weather(im,env,t,foreground=False):
    d=ImageDraw.Draw(im,"RGBA");seed=env.seed
    if env.kind=="interior":return
    if env.weather=="mist":
        if foreground:
            for k in range(4):
                x=(k*359+t*15)%(W+500)-250;y=345+k*65
                d.ellipse((x,y,x+460,y+34),fill=(215,225,218,21))
        else:
            for k in range(5):
                x=(k*281+t*10)%(W+400)-200;y=195+k*37
                d.ellipse((x,y,x+380,y+24),fill=(219,229,225,26))
    elif env.weather in ("rain","snow"):
        count=50 if foreground else 95;speed=265 if env.weather=="rain" else 48
        for k in range(count):
            x=(k*137+seed*19+t*(45 if env.weather=="rain" else 13))%W
            y=(k*71+seed*11+t*speed)%H
            if env.weather=="rain":d.line((x,y,x+7,y+22),fill=(192,214,233,125 if foreground else 75),width=2 if foreground else 1)
            else:
                x+=8*math.sin(t+k);r=2 if foreground else 1
                d.ellipse((x-r,y-r,x+r,y+r),fill=(238,244,250,190 if foreground else 105))
    elif not foreground and env.kind in ("forest","courtyard"):
        for k in range(12):
            x=(k*139+seed*3+t*(14+k%4*8))%W;y=235+(k*53+t*5)%230
            d.ellipse((x,y,x+5,y+2),fill=(231,203,142,150))
def paint_front(im,env,t):
    fore=static_layers(env)[4];im.paste(fore,(0,0),fore)
    paint_weather(im,env,t,True)
def render_location(env,cam=None,t=0.):
    cam=cam or Camera(W/2,H/2,1.)
    im=paint_back(env,cam);paint_weather(im,env,t);paint_front(im,env,t);return im
