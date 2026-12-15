import unittest
import numpy as np
from render_pixel import *
class PixelTests(unittest.TestCase):
    def test_story(self):
        doc,lines=load_story();self.assertEqual(len(doc["scenes"]),6);self.assertGreaterEqual(len(lines),60)
        tl,events,end=compile_timeline(lines,[np.ones(SR*4,np.float32)]*len(lines))
        self.assertTrue(all(a["end"]==b["start"] and a["after"]==b["before"] for a,b in zip(tl,tl[1:])))
        self.assertTrue(all(0<=e["sample"]<end*UNIT for e in events))
        self.assertTrue(any(e["asset"]=="gong" for e in events))
        self.assertTrue(any(e["asset"]=="clash" for e in events))
        self.assertEqual(tl[-1]["after"]["la"],False)
    def test_original_frames(self):
        art=Art()
        for role in ("lin","mei"):
            for direction in ("left","right","up","down"):
                for row in range(5):self.assertIsNotNone(art.sprite(role,direction,row).getbbox())
            self.assertIsNotNone(art.sprite(role,"left",6,True).getbbox())
        self.assertEqual(art.world.size,(512,320))
    def test_actual_render(self):
        doc,lines=load_story();art=Art();tl,ev,end=compile_timeline(lines,[np.ones(SR*4,np.float32)]*len(lines));film=Film(art,tl,doc,end)
        for line in tl:
            self.assertEqual(film.frame(line["action_start"]+int(line["action_frames"]*.65)).size,(W,H))
        self.assertEqual(film.frame(end+8*FPS).size,(W,H))
if __name__=="__main__":unittest.main()
