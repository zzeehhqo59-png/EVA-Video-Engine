import unittest
from continuity import Actor,Prop,Location,Event,Story,ContinuityError
from demo import sample,at,inside

class ContinuityTests(unittest.TestCase):
    def test_draw_and_return(self):
        s=sample()
        self.assertEqual(s.snapshot(0)["props"]["sword"]["location"]["ref"],"sheath")
        mid=s.snapshot(21)
        self.assertEqual(mid["transition"]["phase"],"transfer")
        self.assertEqual(mid["transition"]["source"]["ref"],"sheath")
        self.assertEqual(s.snapshot(30)["props"]["sword"]["location"]["slot"],"right_hand")
        self.assertEqual(s.snapshot(102)["props"]["sword"]["location"]["ref"],"sheath")
        self.assertEqual(s.snapshot(102)["props"]["sheath"]["location"]["slot"],"waist_left")
    def test_cross_scene(self):
        s=sample()
        self.assertEqual(s.scene(0,180)["end"],s.scene(180,372)["start"])
        self.assertEqual(s.snapshot(162)["props"]["book"]["location"]["ref"],"mei")
        self.assertEqual(s.snapshot(222)["props"]["book"]["location"]["ref"],"bag")
    def test_flight(self):
        s=sample()
        self.assertEqual(s.snapshot(288)["actors"]["mei"]["altitude"],30)
        self.assertEqual(s.snapshot(300)["actors"]["mei"]["altitude"],60)
        self.assertEqual(s.snapshot(372)["actors"]["mei"]["altitude"],0)
        with self.assertRaises(ContinuityError):Story([Actor("a",frozenset())],[],[Event(1,5,"a","takeoff",altitude=50)])
    def test_magic_requires_ability(self):
        s=sample()
        self.assertEqual(s.snapshot(54)["props"]["sword"]["location"]["kind"],"floating")
        self.assertEqual(s.snapshot(246)["props"]["pill"]["location"]["slot"],"left_hand")
        self.assertEqual(s.snapshot(270)["props"]["pill"]["location"]["ref"],"ring")
        with self.assertRaises(ContinuityError):Story([Actor("a",frozenset())],[Prop("r","ring",at("a","ring"),2,magical=True),Prop("p","pill",inside("r"))],[Event(1,8,"a","summon","p",at("a","right_hand"))])
    def test_no_teleport_or_duplicate(self):
        a=Actor("a",frozenset())
        p=Prop("x","book",Location("ground","yard",x=200))
        for action in ("retrieve","equip","summon","pick_up"):
            with self.subTest(action=action),self.assertRaises(ContinuityError):Story([a],[p],[Event(1,8,"a",action,"x",at("a","right_hand"))])
        with self.assertRaises(ContinuityError):Story([a],[p,p])
    def test_slots_and_capacity(self):
        a=Actor("a",frozenset())
        with self.assertRaises(ContinuityError):Story([a],[Prop("x","x",at("a","right_hand")),Prop("y","y",at("a","right_hand"))])
        with self.assertRaises(ContinuityError):Story([a],[Prop("bag","bag",at("a","back"),1),Prop("x","x",inside("bag")),Prop("y","y",inside("bag"))])
    def test_bad_event_and_container(self):
        a=Actor("a",frozenset())
        with self.assertRaises(ContinuityError):Story([a],[Prop("x","bag",inside("y"),1),Prop("y","bag",inside("x"),1)])
        with self.assertRaises(ContinuityError):Story([a],[],[Event(2,1,"a","land")])
    def test_cannot_steal_from_bag(self):
        a=Actor("a",frozenset());b=Actor("b",frozenset())
        with self.assertRaises(ContinuityError):Story([a,b],[Prop("bag","bag",at("b","back"),2),Prop("book","book",inside("bag"))],[Event(1,8,"a","retrieve","book",at("a","right_hand"))])
    def test_far_handoff(self):
        a=Actor("a",frozenset());b=Actor("b",frozenset(),300)
        with self.assertRaises(ContinuityError):Story([a,b],[Prop("book","book",at("a","right_hand"))],[Event(1,8,"a","handoff","book",at("b","right_hand"))])

if __name__=="__main__":unittest.main()
