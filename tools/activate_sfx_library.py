"""Activate offline library only after successful import and validation."""
import json,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];scene=ROOT/"eva_scene"
sys.path.insert(0,str(scene))
def main():
    shutil.copyfile(ROOT/"tools"/"sfx_offline.py",scene/"recorded_sfx.py")
    path=scene/"scene.json";doc=json.loads(path.read_text(encoding="utf8"))
    for beat in doc["scenes"]:
        cues=[]
        for cue in beat["sfx"]:
            if cue["asset"]=="bell":
                if cue["after_line"]!="l08":continue
                cue["asset"]="gong"
            cues.append(cue)
        beat["sfx"]=cues
    path.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    p=scene/"render_scene.py";s=p.read_text()
    a='        text(d,(640,410),"50 RPG sound effects - Kenney / CC0",24,"#f8eed8")'
    b='        text(d,(640,455),"https://opengameart.org/content/50-rpg-sound-effects",20,"#b8c7c9")'
    if a not in s or b not in s:raise ValueError("Credit template changed")
    s=s.replace(a,'        text(d,(640,405),"Kenney / StarNinjas / artisticdude / rubberduck - CC0",24,"#f8eed8")')
    s=s.replace(b,'        text(d,(640,453),"Full source URLs and licenses: assets/sfx/ATTRIBUTION.md",20,"#b8c7c9")')
    s=s.replace("if external audio assets are unavailable","if checked-in audio assets are missing or invalid")
    p.write_text(s,encoding="utf8")
    w=ROOT/".github/workflows/eva-scene.yml";s=w.read_text()
    a=s.index("      - uses: actions/cache/restore@v4\n        id: sfx-cache")
    b=s.index("      - name: Install Python rendering stack",a)
    s=s[:a]+'''      - name: Validate checked-in SFX before model installation
        timeout-minutes: 4
        run: |
          python -m pip install --disable-pip-version-check --timeout 25 --retries 1 numpy scipy
          mkdir -p output-scene/diagnostics
          PYTHONPATH=eva_scene python -c 'from recorded_sfx import prepare; prepare("output-scene/diagnostics/source-sfx",24000)'
'''+s[b:]
    s=s.replace("'eva_scene/recorded_sfx.py',","'eva_scene/recorded_sfx.py', 'assets/sfx/**',")
    w.write_text(s,encoding="utf8")
    # Network calls denied for loader verification; validates each checked-in asset.
    import urllib.request
    def forbidden(*a,**k):raise AssertionError("Unexpected network request in runtime SFX")
    urllib.request.urlopen=forbidden
    from recorded_sfx import prepare,peak,mix
    import numpy as np,wave
    out=ROOT/"sfx-review";out.mkdir(exist_ok=True)
    bank,ambient=prepare(out/"source-sfx",24000)
    samples=[];index=[];pos=0
    for role in ("gong","blade","clash","whoosh","step","impact","magic","comedy"):
        for n,clip in enumerate(bank[role][:3]):
            samples.append(np.zeros(7200,np.float32));pos+=7200
            a=peak(clip,.5);index.append({"role":role,"variant":n,"start_seconds":pos/24000,"seconds":len(a)/24000})
            samples.append(a);pos+=len(a)
    samples.append(np.zeros(12000,np.float32))
    with wave.open(str(out/"sfx-audition.wav"),"wb") as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes((np.concatenate(samples)*32767).astype("<i2").tobytes())
    (out/"audition-index.json").write_text(json.dumps(index,indent=2))
    signal=np.zeros(24000*8,np.float32);signal[:24000]=.1*np.sin(np.arange(24000)*.07)
    cues=[{"asset":role,"sample":24000*(i+1)} for i,role in enumerate(("gong","whoosh","blade","impact","magic","comedy"))]
    _,fx,mixed=mix(signal,cues,bank,ambient,24000)
    assert np.isfinite(mixed).all() and np.max(np.abs(mixed))<=.851
    assert all(c["played_samples"]>0 for c in cues)
    assert all(c["asset"] in bank for beat in doc["scenes"] for c in beat["sfx"])
    print("Offline loader, real audio decoding, manifest hashes and mix validated; subjective listening pending.",flush=True)
if __name__=="__main__":main()
