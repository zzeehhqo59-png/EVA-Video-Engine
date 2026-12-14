import unittest,json,math
from dataclasses import FrozenInstanceError
from pathlib import Path
from PIL import ImageColor
from character_builder import PROFILES,parse_profiles,profile
from render_scene import sprite,background,validate_text_assets,draw_character_header
from arm_rig import arm_joints,CANVAS
from prop_motion import View,draw_cast,showcase_story
from acting import EMOTIONS
from walk_rig import travel
class CharacterTests(unittest.TestCase):
    def test_validation(self):
        data=json.loads((Path(__file__).parent/"characters.json").read_text(encoding="utf8"))
        self.assertEqual(len(parse_profiles(data)),6)
        data["characters"]["hero"]["skin"]="invalid"
        with self.assertRaises(ValueError):parse_profiles(data)
        with self.assertRaises(ValueError):profile("missing")
        with self.assertRaises(FrozenInstanceError):profile("hero").skin="#000000"
    def test_distinct_art_and_rig(self):
        images=[]
        for id in PROFILES:
            im=sprite(id,1,"idle",False,False,False,managed_props=True)
            self.assertEqual(im.size,CANVAS);self.assertIsNotNone(im.getbbox());images.append(im.tobytes())
            _,_,_,hand,_=arm_joints(1,"idle",0,False)
            self.assertEqual(im.getpixel(tuple(round(v) for v in hand))[:3],ImageColor.getrgb(profile(id).skin))
        self.assertEqual(len(set(images)),len(PROFILES))
    def test_walk_and_face_reuse(self):
        _,gait,tick,_=travel(300,400,1,3,1)
        for id in PROFILES:
            a=sprite(id,1,"walk",False,False,False,tick,False,gait,True,expression=EMOTIONS["happy"])
            b=sprite(id,1,"walk",False,False,False,tick,False,gait,True,expression=EMOTIONS["sad"])
            self.assertNotEqual(a.tobytes(),b.tobytes())
            self.assertEqual(a.size,CANVAS)
    def test_prop_contact_preserves_skin(self):
        im=background();s=showcase_story()
        views=[View("hero","pilot",535,527,1),View("girl","guardian",725,527,-1)]
        l=draw_cast(im,s.snapshot(48),views,sprite)
        hand=l.views["girl"].hand("right_hand")
        self.assertLess(math.dist(hand,l.items["sword"]["p"]),1e-5)
        self.assertEqual(im.getpixel(tuple(round(v) for v in hand)),ImageColor.getrgb(profile("guardian").skin))
    def test_mirror_and_silhouette(self):
        from PIL import Image
        for id in PROFILES:
            a=sprite(id,1,"idle",False,False,False,managed_props=True)
            b=sprite(id,-1,"idle",False,False,False,managed_props=True)
            self.assertEqual(a.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes(),b.tobytes())
    def test_bilingual_character_preview_header(self):
        from PIL import Image,ImageDraw
        doc=json.loads((Path(__file__).parent/"scene.json").read_text(encoding="utf8"))
        validate_text_assets(doc)
        for id in PROFILES:
            im=Image.new("RGB",(640,35),"#17272e")
            draw_character_header(ImageDraw.Draw(im),profile(id))
            # Both label regions must contain rendered text, not merely a separator.
            for region in ((0,0,300,35),(340,0,640,35)):
                colors=im.crop(region).getcolors(maxcolors=100000)
                self.assertTrue(any(color!=(23,39,46) for count,color in colors))
if __name__=="__main__":unittest.main()
