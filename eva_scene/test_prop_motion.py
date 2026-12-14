import math,unittest
from arm_rig import reach_joints
from prop_motion import View,Layout,showcase_story,duel_story
from render_scene import sprite,background
from prop_motion import draw_cast
class PropVisualTests(unittest.TestCase):
    def test_palm_ik(self):
        for side in (-1,1):
            for dx,dy in ((20,20),(-20,40),(0,-25),(12,65),(90,90)):
                target=(260+side*29+dx,213+dy)
                sh,e,w,h,_=reach_joints(side,target)
                self.assertAlmostEqual(math.dist(sh,e),36)
                self.assertAlmostEqual(math.dist(e,w),34)
                self.assertAlmostEqual(math.dist(w,h),10)
                if 8.001<math.dist(sh,target)<79.999:self.assertLess(math.dist(h,target),1e-6)
    def test_prop_states_and_hands(self):
        s=showcase_story()
        views=[View("hero","hero",535,527,1),View("girl","girl",725,527,-1)]
        for f in range(649):
            l=Layout(s.snapshot(f),views)
            for item in l.items.values():
                self.assertTrue(all(math.isfinite(v) for v in (*item["p"],*item["axis"])))
                self.assertTrue(0<=item["visibility"]<=1)
            for (actor,slot),p in l.targets.items():
                v=l.views[actor]
                self.assertLess(math.dist(v.resolve_hand(slot,p),p),1e-5)
        self.assertEqual(Layout(s.snapshot(0),views).items["book"]["visibility"],0)
        self.assertEqual(Layout(s.snapshot(240),views).items["book"]["visibility"],1)
        self.assertEqual(Layout(s.snapshot(396),views).items["book"]["visibility"],0)
    def test_blade_on_palm_at_end_of_draw(self):
        s=showcase_story();views=[View("hero","hero",535,527,1),View("girl","girl",725,527,-1)]
        l=Layout(s.snapshot(48),views)
        self.assertEqual(l.items["sword"]["p"],views[1].hand("right_hand"))
        self.assertLess(math.dist(Layout(s.snapshot(47),views).items["sword"]["p"],l.items["sword"]["p"]),2)
    def test_actual_render(self):
        s=showcase_story();base=background()
        views=[View("hero","hero",535,527,1),View("girl","girl",725,527,-1)]
        frames=[]
        for f in (0,48,96,192,240,300,396,432,516,624):
            im=base.copy();draw_cast(im,s.snapshot(f),views,sprite);frames.append(im.tobytes())
        self.assertGreater(len(set(frames)),5)
        self.assertEqual(frames[0],frames[-1])
    def test_duel_keeps_sheath(self):
        s=duel_story([0,60,120,180,240],[{"beat":x} for x in ("arrival","challenge","duel","magic","ending")])
        self.assertEqual(s.snapshot(0)["props"]["sword"]["location"]["ref"],"sheath")
        self.assertEqual(s.snapshot(120)["props"]["sword"]["location"]["slot"],"right_hand")
        self.assertEqual(s.snapshot(240)["props"]["sword"]["location"]["ref"],"sheath")
if __name__=="__main__":unittest.main()
