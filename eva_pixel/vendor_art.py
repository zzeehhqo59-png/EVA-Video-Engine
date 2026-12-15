"""One-time fetch of explicitly licensed, original PNGs. Never draws or modifies sprite sheets."""
import argparse,hashlib,json,urllib.request,os,tempfile
from pathlib import Path
from PIL import Image
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent/"assets"/"pixel"
LOCK=json.loads((HERE/"art-lock.json").read_text(encoding="utf8"))
def git_hash(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def verify(root=ROOT):
    root=Path(root)
    for f in LOCK["files"]:
        path=root/f["file"];raw=path.read_bytes()
        if git_hash(raw)!=f["git_blob"]:raise ValueError("Original art hash mismatch: "+f["file"])
        with Image.open(path) as im:
            if im.format!="PNG":raise ValueError("Not PNG: "+f["file"])
            im.verify()
    for name in ("lin.png","mei.png"):
        with Image.open(root/name) as im:
            w,h=im.size
            if w%4 or h%7 or w//4!=h//7 or not 16<=w//4<=64:raise ValueError("Unexpected upstream 4x7 sprite grid")
    return root
def install():
    if (ROOT/"ATTRIBUTION.md").exists():
        verify();print("Already vendored: no network used");return
    if ROOT.exists():raise ValueError("Partial existing asset folder; refusing to overwrite")
    ROOT.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT.parent) as td:
        stage=Path(td)/"pixel";stage.mkdir()
        for f in LOCK["files"]:
            url="https://raw.githubusercontent.com/pixel-boy/NinjaAdventure/"+LOCK["revision"]+"/"+f["path"]
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"EVA-Video-Engine/1.0"}),timeout=30) as r:
                raw=r.read(2*1024*1024+1)
            if len(raw)>2*1024*1024 or git_hash(raw)!=f["git_blob"]:raise ValueError("Source file differs from locked original: "+url)
            (stage/f["file"]).write_bytes(raw);print("Verified original",f["file"],len(raw),flush=True)
        verify(stage)
        (stage/"ATTRIBUTION.md").write_text("# Original pixel artwork\n\nNinja Adventure Asset Pack by Pixel-boy and AAA, CC0 1.0.\n\n"+LOCK["source"]+"\n\n"+LOCK["license_url"]+"\n\nPinned upstream asset files from "+LOCK["upstream"]+"/tree/"+LOCK["revision"]+". Original PNG bytes unchanged; cropped frames, tile placement, lighting, scaling and composition are performed only during rendering. See eva_pixel/art-lock.json for file-level Git blob hashes.\n",encoding="utf8")
        stage.rename(ROOT)
    verify()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--verify",action="store_true");args=ap.parse_args()
    verify() if args.verify else install()
