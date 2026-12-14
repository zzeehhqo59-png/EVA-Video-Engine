import unittest
from PIL import Image,ImageDraw,ImageChops
from preview import art_layer,draw_character,courtyard_at,frame_at,profile,head,clothes,back_hair,accessories,draw_face,EMOTIONS,INK
from rig import evaluate,THIGH,SHIN,END
class StyleTests(unittest.TestCase):
    def assert_same_silhouette(self,old,new):
        a=old.getchannel("A").point(lambda v:255 if v else 0)
        b=new.getchannel("A").point(lambda v:255 if v else 0)
        union=ImageChops.lighter(a,b).histogram()[255];inter=ImageChops.darker(a,b).histogram()[255]
        if union:self.assertGreater(inter/union,.96)
        else:self.assertEqual(a.tobytes(),b.tobytes())
    def test_original_art_layers(self):
        for role in ("hero","girl"):
            p=profile(role)
            old=Image.new("RGBA",(250,300));d=ImageDraw.Draw(old)
            head(d,p);draw_face(d,role,EMOTIONS["neutral"],0,1.,0,INK,iris=p.iris,skin=p.skin);accessories(d,p)
            self.assert_same_silhouette(old,art_layer(role,"head"))
            old=Image.new("RGBA",(250,300));clothes(ImageDraw.Draw(old),p)
            self.assert_same_silhouette(old,art_layer(role,"robe"))
            old=Image.new("RGBA",(250,300));back_hair(ImageDraw.Draw(old),p)
            self.assert_same_silhouette(old,art_layer(role,"back_hair"))
    def test_original_face_is_actually_rendered(self):
        p=evaluate(0)
        for role in ("hero","girl"):
            im=Image.new("RGB",(500,500),"white")
            draw_character(im,p,0,role,(250,240+p.joints["head"][1]),1.)
            src=art_layer(role,"head")
            # Head anchor (125,120) lands at (250,240); check actual opaque pixels.
            for x,y in ((99,126),(153,126),(125,157),(125,82),(93,155)):
                self.assertEqual(src.getpixel((x,y))[3],255)
                a=im.getpixel((x+125,y+120));b=src.getpixel((x,y))[:3]
                self.assertLessEqual(max(abs(c-d) for c,d in zip(a,b)),1)
    def test_compact_proportions(self):
        p=evaluate(0)
        self.assertLess(THIGH+SHIN,55)
        self.assertGreater(art_layer("hero","head").getbbox()[3]-art_layer("hero","head").getbbox()[1],165)
        self.assertLess(p.joints["pelvis"][1],65)
    def test_review_renders(self):
        self.assertEqual(frame_at(0).size,(960,540))
        self.assertNotEqual(frame_at(18).tobytes(),frame_at(24).tobytes())
        self.assertEqual(courtyard_at(0).size,(1280,720))
        self.assertNotEqual(courtyard_at(0).tobytes(),courtyard_at(END).tobytes())
if __name__=="__main__":unittest.main()
