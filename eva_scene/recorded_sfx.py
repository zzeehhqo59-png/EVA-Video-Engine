"""Offline SFX loader. No HTTP client, cache download, or synthetic fallback."""
import hashlib,json,subprocess
from pathlib import Path
import numpy as np
from scipy.ndimage import maximum_filter1d,uniform_filter1d

ROOT=Path(__file__).resolve().parents[1]/"assets"/"sfx"
LICENSES={"CC0-1.0","CC-BY-3.0"}
REQUIRED={"step","whoosh","impact","gong","magic","comedy","ambience","blade","clash"}
def decode(path,sr):
    a=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-ac","1","-ar",str(sr),"-f","f32le","-"],timeout=30),dtype="<f4").copy()
    if len(a)<sr*.04 or not np.isfinite(a).all() or np.max(np.abs(a))<.002:raise ValueError("Invalid SFX "+str(path))
    return a
def prepare(directory,sr,root=ROOT):
    root=Path(root);directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((root/"manifest.json").read_text(encoding="utf8"))
    if manifest["version"]!=1:raise ValueError("Unsupported SFX manifest")
    sources=manifest["sources"];records=manifest["assets"];bank={};seen=set()
    for item in records:
        relative=Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts or item["path"] in seen:raise ValueError("Unsafe or duplicate asset path")
        seen.add(item["path"]);p=root/relative;src=sources[item["pack"]]
        if src["license"] not in LICENSES or not src["creator"] or not src["source"]:raise ValueError("Missing redistribution license")
        if hashlib.sha256(p.read_bytes()).hexdigest()!=item["sha256"]:raise ValueError("SFX checksum mismatch: "+str(p))
        a=decode(p,sr)
        for role in item["roles"]:
            if role=="library":continue
            clip=a.copy()
            if role!="ambience":
                active=np.flatnonzero(np.abs(clip)>.012*np.max(np.abs(clip)))
                if len(active):clip=clip[max(0,active[0]-sr//100):min(len(clip),active[-1]+sr//20)]
                clip*=np.minimum(np.arange(len(clip))/max(1,sr*.005),1)
                clip*=np.minimum((len(clip)-1-np.arange(len(clip)))/max(1,sr*.015),1)
            bank.setdefault(role,[]).append(clip.astype(np.float32))
    if REQUIRED-set(bank):raise ValueError("Missing roles: "+str(sorted(REQUIRED-set(bank))))
    if len(bank["whoosh"])<3 or len(bank["gong"])<1 or len(bank["step"])<3:raise ValueError("Too few SFX variations")
    ambient=np.concatenate(bank.pop("ambience"))
    (directory.parent/"sfx-credits.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf8")
    (directory.parent/"sfx-attribution.txt").write_text((root/"ATTRIBUTION.md").read_text(encoding="utf8"),encoding="utf8")
    print("OFFLINE SFX verified:",len(records),"files; roles:",{k:len(v) for k,v in bank.items()},flush=True)
    return bank,ambient

def peak(a,level):
    return a*(level/max(float(np.max(np.abs(a))),1e-8))
def loop(a,n,sr):
    # Equal-power-style smooth overlap, no repeated hard cuts.
    a=peak(a,.065);fade=min(sr//2,len(a)//4);step=len(a)-fade
    if step<1:raise ValueError("Ambience too short")
    out=np.zeros(n,dtype=np.float32)
    for start in range(0,n,step):
        x=a.copy()
        if start:x[:fade]*=np.linspace(0,1,fade)
        x[-fade:]*=np.linspace(1,0,fade)
        count=min(len(x),n-start);out[start:start+count]+=x[:count]
    return out
def mix(voice,events,bank,ambient,sr):
    n=len(voice);bed=loop(ambient,n,sr);fx=np.zeros((n,2),np.float32)
    levels={"step":.14,"whoosh":.26,"impact":.30,"gong":.24,"blade":.22,"clash":.25,"cloth":.10,"metal":.20,"magic":.25,"comedy":.16}
    counts={}
    for e in events:
        role=e["asset"];i=counts.get(role,0);counts[role]=i+1
        a=peak(bank[role][i%len(bank[role])],levels[role])
        at=int(e["sample"]);m=min(n-at,len(a))
        if at<0 or m<=0:raise ValueError("SFX outside timeline")
        pan={"step":-.25,"whoosh":.30,"impact":-.15,"gong":0,"blade":.2,"clash":.1,"cloth":0,"metal":.1,"magic":0,"comedy":0}[role]
        fx[at:at+m,0]+=a[:m]*(1-pan);fx[at:at+m,1]+=a[:m]*(1+pan)
        e["played_samples"]=m
    v=np.asarray(voice,dtype=np.float64)
    active=np.abs(v)>.012
    if not active.any():raise ValueError("Silent narration")
    v*=min(3.,.14/max(float(np.sqrt(np.mean(v[active]**2))),1e-9))
    env=maximum_filter1d(np.abs(v),size=max(1,int(.14*sr)))
    duck=uniform_filter1d(np.where(env>.018,.14,1.),size=max(1,int(.10*sr)))
    combined=v[:,None]+bed[:,None]*np.where(env>.018,.24,.7)[:,None]+fx*duck[:,None]
    combined*=min(1.,.85/max(float(np.max(np.abs(combined))),1e-9))
    return bed,fx,combined.astype(np.float32)
