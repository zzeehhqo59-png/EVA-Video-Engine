import unittest,tempfile
from pathlib import Path
from production import plan_segments,chapter_plan,digest,make_key,concat_quote
from render_scene import credit_frame,FPS,CREDIT_SECONDS
class ProductionTests(unittest.TestCase):
    def test_partition_and_cuts(self):
        s=plan_segments(101,[20,90],30)
        self.assertEqual([(x.start,x.end) for x in s],[(0,20),(20,50),(50,80),(80,90),(90,101)])
        self.assertEqual(sum(x.frames for x in s),101)
    def test_bad_partition(self):
        for args in ((0,[],30),(12,[12],30),(12,[],0),(12,[2.5],30)):
            with self.assertRaises(ValueError):plan_segments(*args)
    def test_hour_plan_and_continuity(self):
        a={"props":{"sword":"sheath"}};b={"props":{"sword":"right_hand"}}
        chapters=[{"id":"a","frames":43200,"initial_state":a,"final_state":b},{"id":"b","frames":43200,"initial_state":b,"final_state":a}]
        p=chapter_plan(chapters);self.assertEqual(p["duration_seconds"],3600)
        self.assertEqual(p["chapters"][0]["end_frame"],p["chapters"][1]["start_frame"])
        self.assertEqual(p["chapters"][0]["final_state_sha256"],p["chapters"][1]["initial_state_sha256"])
        chapters[1]["initial_state"]=a
        with self.assertRaises(ValueError):chapter_plan(chapters)
    def test_budget_and_no_padding(self):
        a={}
        ch=[{"id":"short","frames":100,"initial_state":a,"final_state":a}]
        self.assertEqual(chapter_plan(ch)["total_frames"],100)
        ch[0]["frames"]=86401
        with self.assertRaises(ValueError):chapter_plan(ch)
    def test_fingerprint_invalidates_changed_input(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"asset";p.write_bytes(b"a");k=make_key({"fps":24},[p])
            self.assertEqual(k,make_key({"fps":24},[p]));p.write_bytes(b"b")
            self.assertNotEqual(k,make_key({"fps":24},[p]))
            self.assertNotEqual(make_key({"fps":24},[p]),make_key({"fps":30},[p]))
    def test_credit_raster(self):
        a=credit_frame(0);b=credit_frame(CREDIT_SECONDS*FPS)
        self.assertEqual(a.size,(1280,720));self.assertNotEqual(a.tobytes(),b.tobytes())
        self.assertGreater(len(a.getcolors(maxcolors=1000000)),2)
if __name__=="__main__":unittest.main()
