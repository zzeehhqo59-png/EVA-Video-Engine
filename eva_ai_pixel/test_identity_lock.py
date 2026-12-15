import unittest,tempfile
from pathlib import Path
from identity_lock import reference,approved_frame,validate,verify_bytes,EXPECTED
class IdentityTests(unittest.TestCase):
    def test_originals(self):
        validate()
        for role in EXPECTED:self.assertEqual(reference(role),approved_frame(role,"idle_front"))
    def test_swapped_character(self):
        with self.assertRaises(ValueError):verify_bytes(reference("lin"),EXPECTED["mei"])
    def test_changed_byte(self):
        raw=bytearray(reference("lin"));raw[-1]^=1
        with self.assertRaises(ValueError):verify_bytes(raw,EXPECTED["lin"])
    def test_unknown_pose(self):
        with self.assertRaises(ValueError):approved_frame("lin","walk")
    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileNotFoundError):reference("lin",Path(d))
if __name__=="__main__":unittest.main()
