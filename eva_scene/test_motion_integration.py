import math,unittest
from render_scene import draw_frame,background,preview_timeline,load_director,load_environments,load_effects,duel_story,UNIT,FPS
from motion_adapter import move,stand,arm,paint
from prop_motion import View,Layout
from pathlib import Path
from PIL import Image
import json,numpy as np

class IntegratedMotionTests(unittest.TestCase):
    def test_distance_and_contact(self):
        for a,b,face,duration in ((260,440,1,4.8),(830,650,-1,4.6),(440,368,1,2.4),(650,830,-1,4.8),(440,260,-1,3.6),(20,21,1,1.)):
            prev=None;last=a
            for i in range(201):
                m=move(a,b,duration*i/200,duration,face)
                self.assertGreaterEqual((m.x-last)*(1 if b>a else -1),-1e-6)
                last=m.x
                self.assertTrue(any(f.anchor is not None for f in m.pose.feet.values()))
                if prev is not None and i<200:
                    for side,f in m.pose.feet.items():
                        old=prev.pose.feet[side]
                        if i>1 and f.contact==old.contact and f.anchor and old.anchor:
                            self.assertLess(math.dist(m.xy(f.anchor,527),prev.xy(old.anchor,527)),1e-5)
                prev=m
            self.assertAlmostEqual(last,b)
    def test_hand_matches_layout(self):
        m=move(830,650,1.2,4.6,-1)
        v=View("girl","girl",m.x,527,-1,"ready",motion=m,armed=True)
        self.assertEqual(v.hand("right_hand"),arm(v,"right_hand")[-1])
        for target in ((v.x-45,400),(v.x-10,470),(v.x-150,300)):
            actual=v.resolve_hand("right_hand",target)
            self.assertLess(math.dist(arm(v,"right_hand",actual)[-1],actual),1e-5)
        im=Image.new("RGBA",(1280,720));paint(im,v,{})
        self.assertIsNotNone(im.getbbox())
    def test_actual_duel_render(self):
        doc=json.loads((Path(__file__).parent/"scene.json").read_text(encoding="utf8"))
        lines,starts,ends=preview_timeline(doc);story=duel_story(starts,lines)
        director=load_director(lines,starts,doc["characters"]);env=load_environments(doc);fx=load_effects(doc,lines,starts)
        base=background();voice=np.zeros(ends[-1]*UNIT,np.float32)
        frames=[starts[i]+12 for i in (0,1,7,10,11,12,15,18,24)]
        for f in frames:
            im=draw_frame(base,f/FPS,lines,starts,ends,[],voice,story,director=director,environments=env,effects=fx)
            self.assertEqual(im.size,(1280,720))
if __name__=="__main__":unittest.main()
