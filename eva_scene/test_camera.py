import unittest,math,json
from pathlib import Path
import numpy as np
from PIL import Image
from camera import Camera,Director,apply_camera
from render_scene import background,draw_frame,preview_timeline,load_director,duel_story,UNIT,FPS
class CameraTests(unittest.TestCase):
    def setUp(self):
        self.lines=[{"id":"a"},{"id":"b"},{"id":"c"}];self.starts=[0,48,96]
        self.views={"hero":(430,527,0),"girl":(830,527,0)}
        self.raw={"version":1,"shots":[{"line":"a","mode":"wide"},{"line":"b","mode":"medium","target":"hero","move":"glide","seconds":.5},{"line":"c","mode":"close","target":"girl"}]}
        self.d=Director(self.raw,self.lines,self.starts,self.views)
    def test_clamped_viewport(self):
        for x in (-100,0,640,1280,1500):
            for y in (-100,0,360,720,900):
                c=Camera(x,y,2.3);l,t,r,b=c.box(1280,720)
                self.assertGreaterEqual(l,-1e-8);self.assertGreaterEqual(t,-1e-8)
                self.assertLessEqual(r,1280+1e-8);self.assertLessEqual(b,720+1e-8)
                self.assertAlmostEqual((r-l)/(b-t),16/9)
        self.assertEqual(apply_camera(Image.new("RGB",(1280,720)),Camera(0,0,2.3)).size,(1280,720))
    def test_glide_and_cut(self):
        self.assertEqual(self.d.camera(48,self.views),self.d.camera(47,self.views))
        mid=self.d.camera(54,self.views);end=self.d.camera(60,self.views)
        self.assertGreater(mid.zoom,1);self.assertLess(mid.zoom,end.zoom)
        self.assertEqual(end.zoom,1.7)
        self.assertEqual(self.d.camera(96,self.views).zoom,2.3)
    def test_tracking_and_altitude(self):
        a=self.d.camera(96,self.views)
        b=self.d.camera(96,{**self.views,"girl":(930,527,80)})
        self.assertGreater(b.x,a.x);self.assertLess(b.y,a.y)
    def test_invalid_cues(self):
        for cue in ({"line":"missing","mode":"wide"},{"line":"a","mode":"close","target":"unknown"},{"line":"a","mode":"bad"},{"line":"a","mode":"wide","push":float("nan")}):
            with self.assertRaises(ValueError):Director({"version":1,"shots":[cue]},self.lines,self.starts,self.views)
    def test_two_shot_and_projection(self):
        d=Director({"version":1,"shots":[{"line":"a","mode":"two"}]},self.lines,self.starts,self.views)
        c=d.camera(0,self.views)
        for x,y,z in self.views.values():
            for p in ((x-110,y-270-z),(x+110,y)):
                px,py=c.project(p,1280,720)
                self.assertTrue(0<=px<=1280 and 0<=py<=720)
    def test_actual_scene_subtitles_stay_fixed(self):
        doc=json.loads((Path(__file__).parent/"scene.json").read_text(encoding="utf8"))
        lines,starts,ends=preview_timeline(doc);director=load_director(lines,starts,doc["characters"])
        story=duel_story(starts,lines);base=background();voice=np.zeros(ends[-1]*UNIT,np.float32)
        f=starts[5]+10
        a=draw_frame(base,f/FPS,lines,starts,ends,[],voice,story)
        b=draw_frame(base,f/FPS,lines,starts,ends,[],voice,story,director=director)
        self.assertEqual(a.crop((0,655,1280,720)).tobytes(),b.crop((0,655,1280,720)).tobytes())
        self.assertNotEqual(a.crop((0,35,1280,655)).tobytes(),b.crop((0,35,1280,655)).tobytes())
if __name__=="__main__":unittest.main()
