"""Fail-closed immutable Seed 42 reference lock. No inference or network."""
import hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"assets"/"seed42"
EXPECTED={"lin":"95133a235ba53500bf785dfcb0c45c5b3805a6612a4640f749d9cda50107ef6a",
          "mei":"4bd73d620751db90443e0919b2c920a31b4cc3325d5e2e7d5faadb8744ceb64c"}
def verify_bytes(data,digest):
    if hashlib.sha256(data).hexdigest()!=digest:
        raise ValueError("Identity lock mismatch; refuse to use changed asset")
    if data[:8]!=b"\x89PNG\r\n\x1a\n" or data[12:16]!=b"IHDR" or struct.unpack(">IIBB",data[16:26])!=(32,32,8,6):
        raise ValueError("Expected native 32x32 RGBA PNG")
    return data
def reference(role,root=ROOT):
    if role not in EXPECTED:raise ValueError("Unknown locked character")
    return verify_bytes((root/(role+"-42.png")).read_bytes(),EXPECTED[role])
def approved_frame(role,pose,root=ROOT):
    # Until reviewed, do not fall back to a generated or unrelated pose.
    data=reference(role,root)
    if pose!="idle_front":raise ValueError("Pose has not passed identity review: "+pose)
    return data
def validate(root=ROOT):
    doc=json.loads((root/"identity-lock.json").read_text(encoding="utf8"))
    if doc["seed"]!=42 or set(doc["characters"])!=set(EXPECTED):raise ValueError("Invalid identity manifest")
    for role,digest in EXPECTED.items():
        entry=doc["characters"][role]
        if entry["sha256"]!=digest or entry["reference"]!=role+"-42.png":raise ValueError("Reference metadata mismatch")
        if entry["approved_poses"]!={"idle_front":{"file":role+"-42.png","sha256":digest}}:raise ValueError("Unreviewed pose in lock")
        approved_frame(role,"idle_front",root)
    return doc
if __name__=="__main__":
    validate()
    print("Verified both original Seed 42 files byte-for-byte; only original front idle reference allowed.")
