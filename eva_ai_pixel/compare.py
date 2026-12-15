"""Isolated external AI style test; no animation or production acceptance implied."""
from pathlib import Path
import subprocess,sys,json,hashlib,os
from PIL import Image,ImageDraw,ImageFont
from huggingface_hub import snapshot_download
REPO="ThalisAI/solstice-62m-pixel-art"
from huggingface_hub import HfApi, hf_hub_download
# Resolve the public repository's current commit once, then pin every download
# to that SHA. An earlier revision did not contain the documented checkpoint.
api=HfApi()
info=api.model_info(REPO,revision="main",token=False)
REV=info.sha
if not REV:raise RuntimeError("Cannot resolve upstream revision")
files=api.list_repo_files(REPO,revision=REV,token=False)
preferred=["pytorch/d62-1211/student-20-step.safetensors",
           "onnx/d62-1211/student-20-step/bf16w.onnx",
           "pytorch/d62-1211/teacher.safetensors",
           "pytorch/l62-1204/student-20-step.safetensors",
           "pytorch/l62-1204/teacher.safetensors"]
MODEL=next((p for p in preferred if p in files),None)
if MODEL is None:raise RuntimeError("No supported checkpoint in upstream revision "+REV+": "+repr([p for p in files if p.endswith((".safetensors",".onnx"))]))
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"output-ai-pixel";OUT.mkdir(exist_ok=True)
work=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"eva-solstice-test"
work.mkdir(parents=True,exist_ok=True)
(OUT/"source-selection.json").write_text(json.dumps({"model":REPO,"revision":REV,"checkpoint":MODEL,"available_checkpoints":[p for p in files if p.endswith((".safetensors",".onnx"))]},indent=2),encoding="utf8")
print("Resolved upstream",REV,MODEL,flush=True)
src=Path(snapshot_download(REPO,revision=REV,token=False,local_dir=work/"model",allow_patterns=["*.py","config.json","configs/*","LICENSE*"]))
# Explicit checkpoint download raises on missing file instead of silently
# returning an incomplete snapshot due to allow_patterns filtering.
checkpoint=Path(hf_hub_download(REPO,MODEL,revision=REV,token=False,local_dir=src))
if not checkpoint.is_file() or checkpoint.stat().st_size<10_000_000:raise RuntimeError("Checkpoint incomplete")
encoder_repo="ThalisAI/solstice-prism-60m-t5gemma2b"
encoder_rev=api.model_info(encoder_repo,revision="main",token=False).sha
if not encoder_rev:raise RuntimeError("Cannot resolve Prism revision")
encoder=Path(snapshot_download(encoder_repo,revision=encoder_rev,token=False,local_dir=work/"prism"))
print("Verified model file",checkpoint.stat().st_size,"bytes; Prism",encoder_rev,flush=True)
prompts={
"lin":"chibi chinese swordsman, black topknot, teal robe with gold sash, holding a silver sword, standing, front view",
"mei":"chibi chinese swordswoman, long dark hair, gold hairpin, pink robe, holding a silver sword, standing, front view",
}
records=[]
for role,prompt in prompts.items():
    subprocess.run([sys.executable,str(src/"generate.py"),str(checkpoint),"--device","cpu","--text-encoder",str(encoder),"--prompt",prompt,"--output",str(OUT/(role+".png")),"--batch","4","--seed","41"],cwd=src,check=True,timeout=480)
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
(OUT/"report.json").write_text(json.dumps({"model":REPO,"revision":REV,"checkpoint":MODEL,"text_encoder":encoder_repo+"@"+encoder_rev,"native_size":[32,32],"candidates":records,"license_model":"Apache-2.0 (model card); commercial provenance not fully reviewed","visual_approval":False,"production_approved":False,"limitations":"Still concept images only; no identity-preserving animation or 3D. No assets promoted."},indent=2),encoding="utf8")
print("Verified 8 original AI native pixel concepts; visual review required.")
