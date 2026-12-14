import unittest,math,json
from pathlib import Path
import numpy as np
from acting import EMOTIONS,GESTURES,validate,performance,blink,mouth_level
from arm_rig import arm_joints
from render_scene import sprite
class ActingTests(unittest.TestCase):
    def test_manifest(self):
        root=Path(__file__).parent
        doc=json.loads((root/"scene.json").read_text(encoding="utf8"))
        lines=[l for s in doc["scenes"] for l in s["dialogue"]]
        cues=validate(json.loads((root/"acting_cues.json").read_text(encoding="utf8")),lines,doc["characters"])
        self.assertIn("l26",cues)
        with self.assertRaises(ValueError):validate({"version":1,"lines":{"bad":{}}},lines,doc["characters"])
    def test_lips_and_listener(self):
        lines=[{"id":"a","character":"hero","end_frame":24},{"id":"b","character":"girl","end_frame":48}]
        cue={"a":{"hero":("happy","explain","partner")}}
        voice=np.full(48000,.12,np.float32)
        self.assertEqual(performance(cue,"hero",lines,[0,24],[24,48],0,10,voice,24000).mouth,3)
        self.assertEqual(performance(cue,"girl",lines,[0,24],[24,48],0,10,voice,24000).mouth,0)
        self.assertEqual(performance(cue,"hero",lines,[0,24],[24,48],1,30,voice,24000).gesture,"none")
        self.assertEqual(mouth_level(np.zeros(1000),0,24000),0)
    def test_transition_and_blink(self):
        lines=[{"id":"a","character":"hero","end_frame":30}];cue={"a":{"hero":("happy","explain","partner")}};v=np.zeros(32000)
        self.assertEqual(performance(cue,"hero",lines,[0],[30],0,0,v,24000).expression,EMOTIONS["neutral"])
        self.assertEqual(performance(cue,"hero",lines,[0],[30],0,6,v,24000).expression,EMOTIONS["happy"])
        a=[blink(f,"hero") for f in range(240)];b=[blink(f,"girl") for f in range(240)]
        self.assertIn(0.,a);self.assertIn(.55,a);self.assertNotEqual(a,b)
    def test_gesture_rig(self):
        for g in GESTURES-{"none"}:
            for side in (-1,1):
                for tick in range(25):
                    sh,e,w,h,_=arm_joints(side,"gesture:"+g,tick)
                    self.assertAlmostEqual(math.dist(sh,e),36)
                    self.assertAlmostEqual(math.dist(e,w),34)
                    self.assertAlmostEqual(math.dist(w,h),10)
                self.assertLess(math.dist(arm_joints(side,"gesture:"+g,0)[3],arm_joints(side,"gesture:"+g,24)[3]),1e-7)
    def test_distinct_render(self):
        images=[sprite("hero",1,"idle",False,False,False,managed_props=True,expression=e).tobytes() for e in EMOTIONS.values()]
        self.assertEqual(len(set(images)),len(EMOTIONS))
        hands=[sprite("hero",1,"gesture:"+g,False,False,False,12,managed_props=True).tobytes() for g in GESTURES-{"none"}]
        self.assertEqual(len(set(hands)),len(hands))
if __name__=="__main__":unittest.main()
