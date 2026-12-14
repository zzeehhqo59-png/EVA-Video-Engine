import math,unittest
from rig import evaluate,END,THIGH,SHIN,UPPER,FORE,flex,project,LANDS,length,sub,DISTANCE,REST_PELVIS
class RigTests(unittest.TestCase):
    def test_rest_geometry(self):
        for f in (0,END):
            p=evaluate(f)
            for s in ("L","R"):
                angle=flex(*(p.joints[k+"_"+s] for k in ("hip","knee","ankle")))
                self.assertTrue(5<angle<15,angle)
        self.assertEqual(evaluate(0).root[2],0)
        self.assertEqual(evaluate(END).root[2],DISTANCE)
    def test_all_lengths_and_floor(self):
        for i in range(END*4+1):
            p=evaluate(i/4)
            for s in ("L","R"):
                for a,b,n in (("hip","knee",THIGH),("knee","ankle",SHIN),("shoulder","elbow",UPPER),("elbow","wrist",FORE)):
                    self.assertAlmostEqual(math.dist(p.joints[a+"_"+s],p.joints[b+"_"+s]),n,places=6)
            self.assertTrue(any(f.contact!="swing" for f in p.feet.values()))
            for f in p.feet.values():
                self.assertGreaterEqual(min(f.heel[1],f.ball[1],f.toe[1]),-1e-7)
    def test_contact_anchor_lock(self):
        previous={}
        for i in range(END*4+1):
            p=evaluate(i/4)
            for side,f in p.feet.items():
                if side in previous:
                    old=previous[side]
                    if f.contact==old.contact and f.anchor is not None and old.anchor is not None:
                        self.assertLess(math.dist(f.anchor,old.anchor),1e-7)
                previous[side]=f
    def test_no_rocker_jump(self):
        for t in LANDS:
            for f in (t-13,t-10,t,t+3):
                a=evaluate(f-.0001);b=evaluate(f+.0001)
                for s in (-1,1):
                    for k in ("heel","ball","toe","ankle"):
                        self.assertLess(math.dist(getattr(a.feet[s],k),getattr(b.feet[s],k)),.05,(f,s,k))
    def test_arm_opposition(self):
        p=evaluate(42)
        self.assertLess(p.joints["wrist_L"][2]-p.joints["shoulder_L"][2],p.joints["wrist_R"][2]-p.joints["shoulder_R"][2])
        p=evaluate(54)
        self.assertGreater(p.joints["wrist_L"][2]-p.joints["shoulder_L"][2],p.joints["wrist_R"][2]-p.joints["shoulder_R"][2])
    def test_root_monotone_and_projection(self):
        last=-1
        for i in range(END*4+1):
            p=evaluate(i/4)
            self.assertGreaterEqual(p.root[2]+1e-8,last);last=p.root[2]
            for angle in (0,52,90):
                for q in p.joints.values():self.assertTrue(all(math.isfinite(v) for v in project(q,angle)))
        self.assertAlmostEqual(project((0,0,DISTANCE),90)[0],DISTANCE)
if __name__=="__main__":unittest.main()
