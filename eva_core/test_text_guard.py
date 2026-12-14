import unittest
from text_guard import subtitle, parse_charset, missing
class TextGuardTests(unittest.TestCase):
    def test_separator(self):
        s=subtitle("ผู้บรรยาย","วันนี้เป็นวันประลอง")
        self.assertEqual(s,"ผู้บรรยาย  วันนี้เป็นวันประลอง")
        self.assertNotIn("|",s)
        self.assertNotIn("\u25a1",s)
    def test_missing_glyph(self):
        ranges=parse_charset("20 e01-e3a e40-e4e")
        self.assertEqual(missing("ผู้บรรยาย  วันนี้",ranges),[])
        self.assertEqual(missing("ผู้บรรยาย |",ranges),[124])
    def test_latin_range(self):
        self.assertEqual(missing("EVA / ANIMATION TEST",parse_charset("20-7e")),[])
if __name__=="__main__":unittest.main()
