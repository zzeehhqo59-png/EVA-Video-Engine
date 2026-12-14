import unittest,json
from pathlib import Path
import numpy as np
from PIL import Image
from environment import LOCATIONS,EnvironmentTimeline,parse,paint_back,paint_weather,paint_front,render_location,depth_offset
from camera import Camera,apply_camera
from render_scene import background,draw_frame,preview_timeline,load_environments,load_director,duel_story,UNIT,FPS
class EnvironmentTests(unittest.TestCase):
    def test_manifest(self):
        data=json.loads((Path(__file__).parent/"environments.json").read_text())
        self.assertEqual(len(parse(data)),7)
        self.assertEqual(len({p.kind for p in LOCATIONS.values()}),6)
        data["locations"]["room_night"]["weather"]="rain"
        with self.assertRaises(ValueError):parse(data)
    def test_distinct_locations_and_determinism(self):
        images=[]
        for env in LOCATIONS.values():
            a=render_location(env,t=1);b=render_location(env,t=1)
            self.assertEqual(a.size,(1280,720));self.assertEqual(a.mode,"RGB")
            self.assertEqual(a.tobytes(),b.tobytes());images.append(a.tobytes())
        self.assertEqual(len(set(images)),len(LOCATIONS))
    def test_parallax_ground_anchor(self):
        env=LOCATIONS["sect_day"];a=Camera(450,360,1.7);b=Camera(830,360,1.7)
        self.assertGreater(abs(depth_offset(b,.2)),abs(depth_offset(b,.58)))
        x=paint_back(env,a);y=paint_back(env,b)
        self.assertEqual(x.crop((0,460,1280,720)).tobytes(),y.crop((0,460,1280,720)).tobytes())
        self.assertNotEqual(x.crop((0,0,1280,460)).tobytes(),y.crop((0,0,1280,460)).tobytes())
    def test_weather_moves_and_indoor_stays_clear(self):
        for id in ("forest_rain","mountain_snow","sect_day"):
            env=LOCATIONS[id];a=render_location(env,t=0);b=render_location(env,t=1)
            self.assertNotEqual(a.tobytes(),b.tobytes())
        env=LOCATIONS["room_night"]
        self.assertEqual(render_location(env,t=0).tobytes(),render_location(env,t=1).tobytes())
    def test_timeline_validation(self):
        with self.assertRaises(ValueError):EnvironmentTimeline({"version":1,"scenes":{"a":"missing"}},["a"])
        with self.assertRaises(ValueError):EnvironmentTimeline({"version":1,"scenes":{}},["a"])
    def test_real_scene_and_subtitles(self):
        doc=json.loads((Path(__file__).parent/"scene.json").read_text(encoding="utf8"))
        lines,starts,ends=preview_timeline(doc);env=load_environments(doc)
        self.assertTrue(all(env.at(s["id"]).id=="sect_day" for s in doc["scenes"]))
        d=load_director(lines,starts,doc["characters"]);story=duel_story(starts,lines)
        voice=np.zeros(ends[-1]*UNIT,np.float32);base=background();f=starts[5]+10
        a=draw_frame(base,f/FPS,lines,starts,ends,[],voice,story,director=d)
        b=draw_frame(base,f/FPS,lines,starts,ends,[],voice,story,director=d,environments=env)
        self.assertEqual(a.crop((0,655,1280,720)).tobytes(),b.crop((0,655,1280,720)).tobytes())
        self.assertNotEqual(a.crop((0,35,1280,655)).tobytes(),b.crop((0,35,1280,655)).tobytes())
if __name__=="__main__":unittest.main()
