"""Offline regression tests: clean audio passes, removed ending fails."""
import unittest
import numpy as np
from audio_integrity import mix_aligned, physical_check
from voice_registry import validate_manifest, VOICES
class AudioTests(unittest.TestCase):
    def setUp(self):
        self.sr=24000
        t=np.arange(2*self.sr)/self.sr
        self.v=.22*np.sin(2*np.pi*197*t)*(.25+.75*np.sin(2*np.pi*2.3*t)**2)
        self.b=.035*np.sin(2*np.pi*83*t)
    def test_aligned_mix(self):
        m=mix_aligned(self.v,self.b,self.sr)
        self.assertEqual(len(m),len(self.v))
        self.assertTrue(physical_check(m,self.v,self.sr)["passed"])
    def test_truncated_tail_with_padding(self):
        m=mix_aligned(self.v,self.b,self.sr)
        m[-self.sr//4:]=0
        self.assertFalse(physical_check(m,self.v,self.sr)["passed"])
    def test_replaced_tail_with_music(self):
        m=mix_aligned(self.v,self.b,self.sr)
        m[-self.sr//2:]=self.b[-self.sr//2:]
        self.assertFalse(physical_check(m,self.v,self.sr)["passed"])
    def test_short_buffer(self):
        self.assertFalse(physical_check(self.v[:-100],self.v,self.sr)["passed"])
    def test_registry_and_manifest(self):
        self.assertEqual(len(VOICES),7)
        doc={"version":1,"characters":{"narrator":"thai_som","hero":"newvoice_male"},"scenes":[{"id":"s1","dialogue":[{"id":"l1","character":"hero","display_text":"ทดสอบ","spoken_text":"ทดสอบ"}],"sfx":[{"after_line":"l1","asset":"sword","offset_seconds":0}]}]}
        self.assertIs(validate_manifest(doc),doc)
        doc["characters"]["hero"]="wrong"
        with self.assertRaises(ValueError):validate_manifest(doc)
if __name__=="__main__":unittest.main()
