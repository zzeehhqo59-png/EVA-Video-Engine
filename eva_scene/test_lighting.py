import json,unittest
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from camera import Camera
from environment import LOCATIONS
from lighting import KINDS,Effects,Pulse,ground_shadow,shade_cast,draw_effects,camera_reaction
from render_scene import background,draw_frame,preview_timeline,load_director,load_environments,load_effects,duel_story,UNIT,FPS
class LightingTests(unittest.TestCase):
    def test_timeline_uses_speech_end(self):
        lines=[{"id":"a","end_frame":50}];raw={"version":1,"effects":[{"id":"fx","kind":"dust","actor":"hero","line":"a","anchor":"end","offset":.25,"duration":1,"strength":.8,"shake":3,"seed":1}]}
        fx=Effects(raw,lines,[10],["hero"]);a={"hero":(300,527,0)}
        self.assertEqual(fx.report()[0]["start"],56)
        self.assertEqual(fx.at(55,a),[]);self.assertEqual(fx.at(80,a),[])
        self.assertEqual(fx.at(60,a)[0].x,300)
        raw["effects"][0]["kind"]="invalid"
        with self.assertRaises(ValueError):Effects(raw,lines,[10],["hero"])
    def test_all_effects_deterministic_and_distinct(self):
        images=[]
        for kind in sorted(KINDS):
            def render():
                im=Image.new("RGB",(640,360),"#253743")
                p=Pulse(kind,320,180,.4,.9,23)
                draw_effects(im,[p]);draw_effects(im,[p],True);return im.tobytes()
            a=render();self.assertEqual(a,render())
            self.assertNotEqual(a,Image.new("RGB",(640,360),"#253743").tobytes());images.append(a)
        self.assertEqual(len(set(images)),len(KINDS))
    def test_lighting_preserves_alpha(self):
        im=Image.new("RGBA",(320,240));ImageDraw.Draw(im).ellipse((60,40,260,200),fill=(180,130,90,220))
        day=shade_cast(im,LOCATIONS["sect_day"],[])
        night=shade_cast(im,LOCATIONS["city_night"],[])
        lit=shade_cast(im,LOCATIONS["city_night"],[Pulse("fire",160,120,.4,1,3)])
        self.assertEqual(im.getchannel("A").tobytes(),lit.getchannel("A").tobytes())
        self.assertLess(sum(night.getpixel((160,120))[:3]),sum(day.getpixel((160,120))[:3]))
        self.assertGreater(sum(lit.getpixel((160,120))[:3]),sum(night.getpixel((160,120))[:3]))
    def test_ground_shadow_direction_and_altitude(self):
        a=Image.new("RGB",(1280,720),"white");b=a.copy();c=a.copy()
        ground_shadow(a,640,527,0,LOCATIONS["sect_day"]);ground_shadow(b,640,527,0,LOCATIONS["room_night"]);ground_shadow(c,640,527,90,LOCATIONS["sect_day"])
        self.assertNotEqual(a.tobytes(),b.tobytes());self.assertNotEqual(a.tobytes(),c.tobytes())
        self.assertEqual(a.getpixel((640,200)),(255,255,255))
    def test_camera_shake_bounded_and_idle(self):
        c=Camera(640,360,1)
        self.assertEqual(camera_reaction(c,[]),c)
        p=Pulse("burst",640,360,.22,1,1,7)
        a=camera_reaction(c,[p]);self.assertNotEqual(a,c)
        l,t,r,b=a.box(1280,720);self.assertGreaterEqual(l,-1e-8);self.assertGreaterEqual(t,-1e-8)
        self.assertLessEqual(r,1280+1e-8);self.assertLessEqual(b,720+1e-8)
    def test_real_scene_subtitles_and_vfx(self):
        doc=json.loads((Path(__file__).parent/"scene.json").read_text(encoding="utf8"))
        lines,starts,ends=preview_timeline(doc);env=load_environments(doc);director=load_director(lines,starts,doc["characters"])
        fx=load_effects(doc,lines,starts);story=duel_story(starts,lines);base=background()
        voice=np.zeros(ends[-1]*UNIT,np.float32);f=next(e.start+8 for e in fx.events if e.kind=="aura")
        a=draw_frame(base,f/FPS,lines,starts,ends,[],voice,story,director=director,environments=env)
        b=draw_frame(base,f/FPS,lines,starts,ends,[],voice,story,director=director,environments=env,effects=fx)
        self.assertEqual(a.crop((0,655,1280,720)).tobytes(),b.crop((0,655,1280,720)).tobytes())
        self.assertNotEqual(a.crop((0,35,1280,655)).tobytes(),b.crop((0,35,1280,655)).tobytes())
if __name__=="__main__":unittest.main()
