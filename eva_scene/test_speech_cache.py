import unittest,tempfile
import numpy as np
from speech_cache import SpeechCache
class CacheTests(unittest.TestCase):
    def test_roundtrip_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            c=SpeechCache(d)
            a=np.full(8000,.1,np.float32)
            self.assertIsNone(c.load("x",24000))
            c.save("x",a)
            self.assertTrue(np.array_equal(c.load("x",24000),a))
            (c.path/"x.npy").write_bytes(b"broken")
            self.assertIsNone(c.load("x",24000))
            self.assertEqual(c.hits,1)
if __name__=="__main__":unittest.main()
