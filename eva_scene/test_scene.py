import unittest
import math
from arm_rig import arm_joints, sword_geometry, CANVAS
import numpy as np
from render_scene import allocate, DURATION, FPS, UNIT, background, sprite
class SceneTest(unittest.TestCase):
    def test_timeline(self):
        clips=[np.zeros(UNIT*41+9),np.zeros(UNIT*37)]
        starts,ends=allocate(clips,[1,2])
        self.assertLess(ends[-1],DURATION*FPS)
        self.assertLessEqual(starts[1]-starts[0]-len(clips[0]),13*UNIT)
        self.assertGreaterEqual(starts[1],starts[0]+len(clips[0]))
        self.assertGreaterEqual(ends[-1]*UNIT-starts[-1]-len(clips[-1]),2*FPS*UNIT)
    def test_overflow(self):
        with self.assertRaises(ValueError):allocate([np.zeros(DURATION*FPS*UNIT)],[1])
    def test_sfx_mix(self):
        from recorded_sfx import mix, CHOICES
        sr=24000;t=np.arange(sr*3)/sr
        v=.15*np.sin(t*2*np.pi*220);v[sr:]=0
        a=.1*np.sin(np.arange(sr//4)*2*np.pi*550/sr)
        bank={k:[a] for k in CHOICES}
        events=[{"asset":"whoosh","sample":sr+100}]
        bed,fx,mixed=mix(v,events,bank,a,sr)
        self.assertEqual(mixed.shape,(len(v),2))
        self.assertTrue(np.isfinite(mixed).all())
        self.assertGreater(np.max(np.abs(fx)),.1)
        self.assertLessEqual(np.max(np.abs(mixed)),.851)
    def test_procedural_art(self):
        self.assertEqual(background().size,(1280,720))
        self.assertEqual(sprite("hero",1,"idle",False,False,False).mode,"RGBA")
        self.assertNotEqual(sprite("hero",1,"idle",False,False,False).tobytes(),sprite("hero",1,"idle",True,False,True).tobytes())
    def test_articulated_lengths(self):
        for pose in ("idle","walk","ready","attack"):
            for side in (-1,1):
                for tick in range(24):
                    sh,el,wr,hand,angle=arm_joints(side,pose,tick)
                    self.assertAlmostEqual(math.dist(sh,el),36)
                    self.assertAlmostEqual(math.dist(el,wr),34)
                    self.assertAlmostEqual(math.dist(wr,hand),10)
    def test_sword_follows_hand_and_fits(self):
        for tick in range(24):
            *_,hand,angle=arm_joints(1,"attack",tick)
            g=sword_geometry(hand,angle)
            self.assertAlmostEqual(math.dist(hand,g["blade"][2]),132)
            for x,y in g["blade"]+g["guard"]+[g["pommel"]]:
                self.assertTrue(0<=x<CANVAS[0] and 0<=y<CANVAS[1],(tick,x,y))
        self.assertNotEqual(sprite("girl",1,"attack",False,False,False,0).tobytes(),sprite("girl",1,"attack",False,False,False,6).tobytes())
if __name__=="__main__":unittest.main()
