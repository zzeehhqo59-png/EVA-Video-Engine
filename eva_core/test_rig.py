"""Lightweight checks for existing arm/leg math, without rendering dependencies."""
import math,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"eva_scene"))
from arm_rig import arm_joints,sword_geometry,CANVAS
from walk_rig import foot_targets,travel,leg_joints,REST,LEG
class RigTests(unittest.TestCase):
    def test_arm_lengths_and_sword(self):
        for tick in range(24):
            for pose in ("idle","walk","ready","attack"):
                for side in (-1,1):
                    s,e,w,h,a=arm_joints(side,pose,tick)
                    for p,q,length in ((s,e,36),(e,w,34),(w,h,10)):self.assertAlmostEqual(math.dist(p,q),length)
                    if pose in ("ready","attack") and side==1:
                        g=sword_geometry(h,a)
                        for x,y in g["blade"]+g["guard"]+[g["pommel"]]:
                            self.assertTrue(0<=x<CANVAS[0] and 0<=y<CANVAS[1])
    def test_foot_lock(self):
        for a,b,face in ((260,440,1),(830,650,-1),(440,368,1),(300,700,1)):
            prev=None
            for j in range(361):
                t=j/100;root,feet,lifts,moving,phase=foot_targets(a,b,t,3.6)
                if moving is not None:
                    self.assertEqual(lifts[1-moving],0)
                    if prev and prev[0]==moving:self.assertAlmostEqual(feet[1-moving],prev[1][1-moving])
                prev=(moving,feet)
                _,g,_,_=travel(a,b,t,3.6,face)
                for side in (-1,1):
                    h,k,z=leg_joints(g,side)
                    self.assertAlmostEqual(math.dist(h,k),LEG);self.assertAlmostEqual(math.dist(k,z),LEG)
            self.assertEqual(travel(a,b,3.6,3.6,face),(b,REST,0,False))
if __name__=="__main__":unittest.main()
