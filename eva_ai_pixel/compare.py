"""Isolated external AI style test; no animation or production acceptance implied."""
from pathlib import Path
import subprocess,sys,json,hashlib,os
from PIL import Image,ImageDraw,ImageFont
from huggingface_hub import snapshot_download
REPO="ThalisAI/solstice-62m-pixel-art"
REV="a7c6c625ad378a11f87aa7ee0abe76b1671f7972"
MODEL="pytorch/d62-1211/student-20-step.safetensors"
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"output-ai-pixel";OUT.mkdir(exist_ok=True)
work=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"eva-solstice-test"
work.mkdir(parents=True,exist_ok=True)
src=Path(snapshot_download(REPO,revision=REV,local_dir=work/"model",allow_patterns=["generate.py","model.py","config.json","configs/*",MODEL,"LICENSE","LICENSE.md"]))
prompts={
"lin":"chibi chinese swordsman with black topknot, teal hanfu robe and gold sash, holding a silver sword, full body, front view",
"mei":"chibi chinese swordswoman with long dark hair and gold hairpin, rose pink hanfu robe, holding a silver sword, full body, front view",
}
records=[]
for role,prompt in prompts.items():
    subprocess.run([sys.executable,str(src/"generate.py"),str(src/MODEL),"--device","cpu","--text-encoder","prism-60m","--prompt",prompt,"--output",str(OUT/(role+".png")),"--batch","4","--seed","41"],cwd=src,check=True,timeout=480)
    for seed in range(41,45):
        path=OUT/f"{role}-{seed}.png"
        with Image.open(path) as im:
            if im.size!=(32,32) or im.mode!="RGBA" or im.getchannel("A").getextrema()!=(0,255):raise ValueError("Invalid native pixel sprite: "+path.name)
        records.append({"role":role,"seed":seed,"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"prompt":prompt})
sheet=Image.new("RGB",(4*272,2*308),"#ede8e1");d=ImageDraw.Draw(sheet);font=ImageFont.load_default(size=18)
for i,r in enumerate(records):
    x=(i%4)*272+8;y=(i//4)*308+8
    im=Image.open(OUT/r["file"]).resize((256,256),Image.Resampling.NEAREST)
    sheet.paste(im,(x,y),im.getchannel("A"))
    d.text((x+128,y+276),f'{r["role"].upper()} / seed {r["seed"]}',font=font,fill="#333333",anchor="mm")
sheet.save(OUT/"ai-native-pixel-review.png")
(OUT/"report.json").write_text(json.dumps({"model":REPO,"revision":REV,"checkpoint":MODEL,"text_encoder":"prism-60m (upstream pinned alias)","native_size":[32,32],"candidates":records,"license_model":"Apache-2.0 (model card); commercial provenance not fully reviewed","visual_approval":False,"production_approved":False,"limitations":"Still concept images only; no identity-preserving animation or 3D. No assets promoted."},indent=2),encoding="utf8")
print("Verified 8 original AI native pixel concepts; visual review required.")
