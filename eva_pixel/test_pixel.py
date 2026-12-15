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
    def test_explicit_spoken_repetitions(self):
        _,lines=load_story()
        expected={"learning-01":("ลึก ๆ","ลึกลึก"),"learning-06":("ซ้ำ ๆ","ซ้ำซ้ำ"),
                  "power-05":("ตรง ๆ","ตรงตรง"),"power-07":("จริง ๆ","จริงจริง")}
        repeated={l["id"] for l in lines if "ๆ" in l["display_text"]}
        self.assertEqual(repeated,set(expected))
        for l in lines:
            self.assertNotIn("ๆ",l["spoken_text"])
            if l["id"] in expected:
                before,after=expected[l["id"]]
                self.assertIn(before,l["display_text"])
                self.assertEqual(l["spoken_text"],l["display_text"].replace(before,after))
    def test_reject_unexpanded_repetition(self):
        import tempfile
        from unittest.mock import patch
        import render_pixel
        doc,_=load_story()
        doc["scenes"][0]["dialogue"][0]["spoken_text"]="ลองใหม่ ๆ"
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"story.json").write_text(json.dumps(doc,ensure_ascii=False),encoding="utf8")
            with patch.object(render_pixel,"HERE",root):
                with self.assertRaisesRegex(ValueError,"Unexpanded Thai repetition"):
                    render_pixel.load_story()
    def test_original_frames(self):
        art=Art()
        for role in ("lin","mei"):
            for direction in ("left","right","up","down"):
                for row in range(5):self.assertIsNotNone(art.sprite(role,direction,row).getbbox())
            self.assertIsNotNone(art.sprite(role,"left",6,True).getbbox())
        self.assertEqual(art.world.size,(512,320))
    def test_mixed_script_and_subtitles(self):
        im=Image.new("RGB",(W,H));d=ImageDraw.Draw(im)
        s="เสียงพากย์ Thai Som / NewVoice"
        runs=text_runs(s)
        self.assertEqual("".join(part for part,path in runs),s)
        for part,path in runs:self.assertFalse(missing(part,coverage(path)))
        text(d,(640,100),s,28)
        self.assertIsNotNone(im.getbbox())
        _,lines=load_story()
        for l in lines:
            rows,size=subtitle_layout(NAMES[l["character"]]+" : "+l["display_text"])
            self.assertLessEqual(len(rows),2)
            self.assertTrue(all(text_layout(r,size)[1]<=1160 for r in rows))
            draw_subtitle(d,NAMES[l["character"]]+" : "+l["display_text"])
        with self.assertRaises(ValueError):text_runs(chr(0x10FFFF))
    def test_actual_render(self):
        doc,lines=load_story();art=Art();tl,ev,end=compile_timeline(lines,[np.ones(SR*4,np.float32)]*len(lines));film=Film(art,tl,doc,end)
        for line in tl:
            self.assertEqual(film.frame(line["action_start"]+int(line["action_frames"]*.65)).size,(W,H))
        self.assertEqual(film.frame(end+8*FPS).size,(W,H))
if __name__=="__main__":unittest.main()
