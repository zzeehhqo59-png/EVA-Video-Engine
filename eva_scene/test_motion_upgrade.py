"""Regression gates for the walk, arm swing, strike and action-timed SFX (vivi-upgrade).
Engineering checks only: they do not prove the motion looks good; inspect frames too."""
import unittest,math,json,hashlib
from pathlib import Path
from walk_rig import foot_targets,travel,leg_joints,footfalls,distance_progress,ramp_seconds,REST,LEG,plan
from arm_rig import arm_joints,walk_swing,back_arm,strike_angles,GUARD,CANVAS
from prop_motion import View,BLADE_DRAWN
import render_scene as R

WALKS=[(s[4],s[5],s[6],s[7]) for s in R.WALKS]

class WalkTests(unittest.TestCase):
    def test_constant_cruise_speed(self):
        for a,b,sec,face in WALKS:
            r=ramp_seconds(sec);v=[]
            for f in range(int(math.ceil(r*24))+1,int((sec-r)*24)):
                v.append(abs(foot_targets(a,b,(f+1)/24,sec)[0]-foot_targets(a,b,f/24,sec)[0]))
            self.assertTrue(v)
            self.assertLess(max(v)-min(v),1e-6,(a,b))
    def test_planted_feet_do_not_slide_in_world(self):
        for a,b,sec,face in WALKS:
            prev=None
            for f in range(int(sec*24)+1):
                root,gait,_,moving=travel(a,b,f/24,sec,face)
                v=View("hero","hero",root,527,face,gait=gait)
                world=[]
                for side,i in ((-1,0),(1,2)):
                    x=260+side*12+gait[i]
                    world.append((v.world((x,0))[0],gait[i+1]==0))
                if prev is not None:
                    for k in (0,1):
                        _,_,lifts,mv,_=foot_targets(a,b,f/24,sec)
                        stance=mv is not None and mv!=k
                        if stance and world[k][1] and prev[k][1]:
                            self.assertEqual(world[k][0],prev[k][0],(a,b,f,k))
                prev=world
    def test_alternating_steps_and_reach(self):
        for a,b,sec,face in WALKS:
            steps,_=plan(a,b)
            self.assertEqual(len(footfalls(a,b,sec)),steps+1)
            order=[]
            for f in range(int(sec*24)+1):
                _,_,lifts,mv,_=foot_targets(a,b,f/24,sec)
                if mv is not None and lifts[mv]>0 and (not order or order[-1]!=mv):order.append(mv)
                g=travel(a,b,f/24,sec,face)[1]
                for side in (-1,1):leg_joints(g,side)
            self.assertTrue(all(x!=y for x,y in zip(order,order[1:])),order)
    def test_neutral_stance_is_nearly_straight(self):
        hip,knee,ankle=leg_joints(REST,1)
        self.assertLess(abs(knee[0]-hip[0]),10)
        self.assertGreater(LEG*2-math.dist(hip,ankle),0)

class ArmTests(unittest.TestCase):
    def test_arms_swing_opposite_not_mirrored(self):
        a,b,sec,face=WALKS[0]
        seen=0
        for f in range(int(sec*24)+1):
            g=travel(a,b,f/24,sec,face)[1]
            if g==REST or abs(g[0]-g[2])<12:continue
            sl,sr=walk_swing(-1,g),walk_swing(1,g)
            self.assertLess(sl*sr,0)
            # Forward arm leans toward facing (+x) and only one arm is behind the torso.
            fwd=-1 if sl>0 else 1
            hand_f=arm_joints(fwd,"walk",0,False,g)[3];hand_b=arm_joints(-fwd,"walk",0,False,g)[3]
            self.assertTrue(back_arm(-fwd,"walk",g));self.assertFalse(back_arm(fwd,"walk",g))
            self.assertNotEqual(round(hand_f[1]),round(hand_b[1]))
            seen+=1
        self.assertGreater(seen,10)
    def test_no_automatic_speech_waving(self):
        for side in (-1,1):
            for tick in range(24):
                self.assertEqual(arm_joints(side,"idle",tick,True),arm_joints(side,"idle",tick,False))
    def test_strike_is_one_shot(self):
        self.assertEqual(strike_angles(0),GUARD);self.assertEqual(strike_angles(1),GUARD)
        self.assertEqual(arm_joints(1,"attack",0)[:4],arm_joints(1,"ready",0)[:4])
        self.assertEqual(arm_joints(1,"attack",23)[:4],arm_joints(1,"ready",0)[:4])
        top=min(arm_joints(1,"attack",t)[3][1] for t in range(24))
        self.assertLess(top,arm_joints(1,"ready",0)[3][1]-40)
    def test_sword_is_long(self):
        self.assertGreaterEqual(BLADE_DRAWN,110)

class ActionSfxTests(unittest.TestCase):
    def setUp(self):
        doc=json.loads((Path(__file__).parent/"scene.json").read_text(encoding="utf8"))
        self.lines,self.starts,self.ends=R.preview_timeline(doc)
        self.fx=R.load_effects(doc,self.lines,self.starts)
    def test_footsteps_follow_footfalls(self):
        ev=R.action_events(self.lines,self.starts,self.fx,self.ends[-1])
        steps=[e for e in ev if e["asset"]=="step"]
        expected=sum(len(footfalls(a,b,sec)) for a,b,sec,_ in WALKS)
        self.assertEqual(len(steps),expected)
        spec=R.WALKS[0];s0=R.walk_start(spec,self.lines,self.starts)
        first=[e["frame"] for e in steps if e["actor"]=="hero"][:len(footfalls(*spec[4:7]))]
        self.assertEqual(first,[int(round(s0+f)) for f in footfalls(*spec[4:7])])
    def test_strike_whoosh_inside_strike(self):
        ev=R.action_events(self.lines,self.starts,self.fx,self.ends[-1])
        for e in ev:
            if e["asset"]=="whoosh":self.assertIsNotNone(R.strike_progress(self.fx,e["frame"]))
        self.assertEqual({e["asset"] for e in ev},{"step","whoosh","impact","magic"})

class VendoredSfxTests(unittest.TestCase):
    def test_manifest_checksums_and_licenses(self):
        root=Path(__file__).parent/"assets"/"sfx"
        m=json.loads((root/"manifest.json").read_text(encoding="utf8"))
        self.assertEqual({p["license"] for p in m["packs"].values()},{"CC0-1.0","CC-BY-3.0"})
        for e in m["files"]:
            self.assertEqual(hashlib.sha256((root/e["path"]).read_bytes()).hexdigest(),e["sha256"],e["path"])
        self.assertIn("CC BY 3.0",(root/"ATTRIBUTION.txt").read_text(encoding="utf8"))
if __name__=="__main__":unittest.main()
