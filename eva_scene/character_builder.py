"""Data-driven original chibi artwork. Same bone anchors for every profile.
Cosmetic accessories are not inventory items; real props use continuity.py.
"""
import json,re
from pathlib import Path
from dataclasses import dataclass
from types import MappingProxyType
from PIL import ImageDraw

HAIR={"topknot","long","short","ponytail","braid","bob"}
COSTUMES={"robe","tunic","school","tech","armor"}
FACES={"round","oval","soft_square"}
BUILDS={"slim","regular","broad"}
ACCESSORIES={"none","hairpin","ribbon","glasses","earrings","headband"}
COLORS=("skin","hair","iris","primary","secondary","accent","trousers","boots")
FIELDS={"name","hair_style","costume","face_shape","build","accessory",*COLORS}
INK="#303744"

@dataclass(frozen=True)
class Profile:
    id:str
    name:str
    hair_style:str
    costume:str
    face_shape:str
    build:str
    accessory:str
    skin:str
    hair:str
    iris:str
    primary:str
    secondary:str
    accent:str
    trousers:str
    boots:str

def parse_profiles(raw):
    if not isinstance(raw,dict) or raw.get("version")!=1 or not isinstance(raw.get("characters"),dict) or not raw["characters"]:
        raise ValueError("Invalid character profile manifest")
    result={}
    for id,p in raw["characters"].items():
        if not isinstance(id,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}",id):
            raise ValueError("Invalid character ID")
        if not isinstance(p,dict) or set(p)!=FIELDS:
            raise ValueError("Character "+id+" has missing/unknown fields")
        if not isinstance(p["name"],str) or not p["name"].strip() or len(p["name"])>60:
            raise ValueError("Invalid character name")
        for key,options in (("hair_style",HAIR),("costume",COSTUMES),("face_shape",FACES),("build",BUILDS),("accessory",ACCESSORIES)):
            if not isinstance(p[key],str) or p[key] not in options:
                raise ValueError("Invalid "+key+" for "+id)
        for key in COLORS:
            if not isinstance(p[key],str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",p[key]):
                raise ValueError("Invalid color "+key+" for "+id)
        result[id]=Profile(id,**p)
    return MappingProxyType(result)

PROFILES=parse_profiles(json.loads(Path(__file__).with_name("characters.json").read_text(encoding="utf8")))
def profile(id):
    if id not in PROFILES:raise ValueError("Unknown visual character "+id)
    return PROFILES[id]

def polygon(d,points,fill,outline=INK,width=2):
    d.polygon(points,fill=fill)
    if outline:d.line([*points,points[0]],fill=outline,width=width,joint="curve")

def back_hair(d,p):
    if p.hair_style=="long":
        d.rounded_rectangle((48,76,202,219),radius=40,fill=p.hair,outline=INK,width=3)
    elif p.hair_style=="ponytail":
        polygon(d,[(179,58),(207,67),(224,103),(222,161),(204,193),(194,154),(204,113),(178,86)],p.hair,width=3)
        d.ellipse((181,65,202,88),fill=p.accent,outline=INK,width=2)
    elif p.hair_style=="braid":
        for i in range(7):
            x=193+round(3*((i%2)*2-1));y=94+i*17
            d.ellipse((x-12,y,x+12,y+24),fill=p.hair,outline=INK,width=2)
        d.rectangle((185,210,201,216),fill=p.accent,outline=INK)

def clothes(d,p):
    # Shoulder and waist anchors are deliberately fixed; silhouette varies safely.
    w={"slim":44,"regular":50,"broad":57}[p.build]
    c,s,a=p.primary,p.secondary,p.accent
    if p.costume=="robe":
        polygon(d,[(90,158),(160,158),(125+w,236),(137,244),(125,229),(113,244),(125-w,236)],c,width=4)
        polygon(d,[(97,158),(128,185),(155,158),(143,207),(107,207)],s)
        d.rectangle((90,205,160,218),fill=a,outline=INK,width=2)
        d.line((125,219,125,232),fill=s,width=2)
    else:
        hem=235 if p.costume=="tunic" else 229
        polygon(d,[(90,158),(160,158),(125+w,hem),(125-w,hem)],c,width=4)
        if p.costume=="tunic":
            polygon(d,[(95,159),(155,159),(145,178),(105,178)],s)
            d.rectangle((90,204,160,215),fill=a,outline=INK,width=2)
            for y in (185,195):d.ellipse((122,y,128,y+6),fill=a,outline=INK)
        elif p.costume=="school":
            polygon(d,[(95,158),(125,178),(155,158),(145,193),(125,184),(105,193)],s)
            polygon(d,[(121,177),(129,177),(134,204),(125,212),(116,204)],a)
            d.line((125,214,125,229),fill=s,width=2)
            d.rectangle((143,192,153,199),fill=a,outline=INK)
        elif p.costume=="tech":
            d.rounded_rectangle((101,170,149,201),radius=5,fill=s,outline=INK,width=2)
            d.line((125,172,125,224),fill=a,width=4)
            d.rectangle((90,208,160,217),fill=INK)
            d.rounded_rectangle((116,205,134,220),radius=3,fill=a,outline=INK)
        elif p.costume=="armor":
            polygon(d,[(88,165),(125,157),(162,165),(152,193),(125,202),(98,193)],s,width=3)
            d.line((98,175,125,185,152,175),fill=a,width=3)
            for x in (100,125,150):
                d.rounded_rectangle((x-11,205,x+11,229),radius=3,fill=s,outline=INK,width=2)
            d.rectangle((112,198,138,211),fill=a,outline=INK,width=2)

def head(d,p):
    h=p.hair;s=p.skin;a=p.accent
    d.ellipse((46,31,204,190),fill=h,outline=INK,width=4)
    if p.hair_style=="topknot":
        d.ellipse((106,8,146,55),fill=h,outline=INK,width=3)
        d.rounded_rectangle((99,37,151,47),radius=4,fill=a)
    if p.face_shape=="round":d.ellipse((56,56,194,185),fill=s,outline=INK,width=4)
    elif p.face_shape=="oval":d.ellipse((61,49,189,191),fill=s,outline=INK,width=4)
    else:d.rounded_rectangle((57,55,193,183),radius=39,fill=s,outline=INK,width=4)
    if p.hair_style in ("topknot","long"):
        pts=[(53,88),(59,56),(92,35),(143,38),(181,53),(196,92),(166,75),(150,112),(125,77),(95,99),(82,73)]
    elif p.hair_style=="short":
        pts=[(49,91),(51,60),(63,37),(83,42),(92,27),(116,37),(140,27),(155,43),(180,35),(200,59),(198,91),(174,76),(159,88),(142,68),(111,86),(89,70),(70,99)]
    elif p.hair_style=="bob":
        pts=[(48,93),(50,59),(85,34),(157,34),(190,51),(202,90),(181,79),(161,88),(153,73),(124,87),(96,77),(72,91),(62,115)]
    else:
        pts=[(52,90),(60,54),(92,34),(152,36),(188,57),(199,90),(179,79),(151,73),(121,92),(94,85),(71,103)]
    polygon(d,pts,h)
    if p.hair_style in ("long","bob"):
        length=178 if p.hair_style=="long" else 146
        for x in (54,194):
            d.rounded_rectangle((x-8,88,x+8,length),radius=7,fill=h,outline=INK,width=2)

def draw_base(d,p):
    back_hair(d,p);clothes(d,p);head(d,p)

def accessories(d,p):
    a=p.accent;kind=p.accessory
    if kind=="hairpin":
        d.line((151,58,183,72),fill=INK,width=6);d.line((151,58,183,72),fill=a,width=3)
        d.ellipse((177,66,189,78),fill=a,outline=INK,width=2)
    elif kind=="ribbon":
        polygon(d,[(168,64),(151,52),(150,77),(168,69),(185,81),(188,57)],a)
        d.ellipse((163,62,174,73),fill=a,outline=INK)
    elif kind=="glasses":
        for x in (99,153):
            d.rounded_rectangle((x-17,110,x+17,143),radius=10,outline=INK,width=3)
        d.line((116,122,136,122),fill=INK,width=3)
    elif kind=="earrings":
        for x in (60,190):
            d.ellipse((x-4,157,x+4,165),fill=a,outline=INK)
            d.line((x,165,x,175),fill=a,width=2)
            d.ellipse((x-4,172,x+4,180),fill=a,outline=INK)
    elif kind=="headband":
        d.arc((57,55,193,125),190,350,fill=a,width=7)
