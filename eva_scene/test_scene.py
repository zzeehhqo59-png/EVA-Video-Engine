import unittest
import numpy as np
from render_scene import allocate, DURATION, FPS, UNIT, synth_effect, background, sprite
class SceneTest(unittest.TestCase):
    def test_timeline(self):
        clips=[np.zeros(UNIT*41+9),np.zeros(UNIT*37)]
        starts,ends=allocate(clips,[1,2])
        self.assertEqual(ends[-1],DURATION*FPS)
        self.assertGreaterEqual(starts[1],starts[0]+len(clips[0]))
        self.assertGreaterEqual(DURATION*FPS*UNIT-starts[-1]-len(clips[-1]),2*FPS*UNIT)
    def test_overflow(self):
        with self.assertRaises(ValueError):allocate([np.zeros(DURATION*FPS*UNIT)],[1])
    def test_sfx(self):
        for name in ["step","bell","whoosh","impact","magic","comedy"]:
            x=synth_effect(name,1)
            self.assertTrue(np.isfinite(x).all())
            self.assertGreater(np.max(np.abs(x)),.005)
    def test_procedural_art(self):
        self.assertEqual(background().size,(1280,720))
        self.assertEqual(sprite("hero",1,"idle",False,False,False).mode,"RGBA")
        self.assertNotEqual(sprite("hero",1,"idle",False,False,False).tobytes(),sprite("hero",1,"idle",True,False,True).tobytes())
if __name__=="__main__":unittest.main()
