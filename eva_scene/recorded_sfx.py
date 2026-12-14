"""Load vendored, checksum-verified free sound effects and mix them; no synth fallback.
Archive download remains only as a checksum-verified fallback."""
import hashlib, io, json, re, subprocess, urllib.request, zipfile, os, html
from urllib.parse import urljoin, unquote, urlparse
from pathlib import Path
import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

PACKS={
 "kenney":("https://opengameart.org/sites/default/files/RPGsounds_Kenney.zip","https://opengameart.org/content/50-rpg-sound-effects","Kenney","CC0-1.0"),
 "reemax":("https://opengameart.org/sites/default/files/soundpack.zip","https://opengameart.org/content/rpg-sound-package","Tuomo Untinen (Reemax), Heroes of Hawks Haven","CC-BY-3.0"),
}
# Source page lists exact Reemax filenames. Kenney footsteps have numbered names.
CHOICES={
 "step":("kenney",("footstep00.ogg","footstep04.ogg","footstep08.ogg")),
 "whoosh":("reemax",("swing.wav",)),
 "impact":("reemax",("hit.wav","smith1.wav")),
 "bell":("reemax",("ring.wav",)),
 "magic":("reemax",("frost.wav","levelup.wav","teleport.wav")),
 "comedy":("reemax",("picklock-fail.wav","ring.wav")),
}
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"EVA-Video/1.0 (CC0 audio asset retrieval)"})
    with urllib.request.urlopen(req,timeout=20) as r:
        data=r.read(70*1024*1024+1)
    if len(data)>70*1024*1024:raise ValueError("Asset too large")
    return data
def archive_bytes(key,url,page):
    """Cache validated ZIPs; discover current official URL if old URL is stale."""
    cache=Path(os.getenv("EVA_SFX_CACHE",".eva-cache/sfx"));cache.mkdir(parents=True,exist_ok=True)
    path=cache/(key+"-"+hashlib.sha256(page.encode()).hexdigest()[:12]+".zip")
    origin=path.with_suffix(".url")
    if path.exists() and origin.exists():
        raw=path.read_bytes()
        if zipfile.is_zipfile(io.BytesIO(raw)):return raw,origin.read_text().strip()
        path.unlink()
    candidates=[url];errors=[]
    for candidate in candidates:
        try:
            print("SFX download:",key,candidate,flush=True)
            raw=get(candidate)
            if not zipfile.is_zipfile(io.BytesIO(raw)):raise ValueError("Response is not ZIP")
            path.write_bytes(raw);origin.write_text(candidate)
            return raw,candidate
        except Exception as ex:errors.append(f"{candidate}: {ex}")
        if candidate==url:
            try:
                markup=get(page).decode("utf8","replace")
                links=re.findall(r"""(?:href|data-url|data-download)\s*=\s*["']([^"']+)["']""",markup,re.I)
                for link in links:
                    full=urljoin(page,html.unescape(link))
                    p=urlparse(full)
                    if p.scheme=="https" and p.hostname==urlparse(page).hostname and unquote(p.path).lower().endswith(".zip") and full not in candidates:
                        candidates.append(full)
                # A known mirror of Kenney's same CC0 RPG pack.
                if key=="kenney":
                    candidates.append("https://opengameart.org/sites/default/files/RPGsounds_Kenney.zip")
            except Exception as ex:errors.append(f"{page}: {ex}")
        if len(candidates)>8:del candidates[8:]
    raise RuntimeError("SFX preflight failed for "+key+": "+"; ".join(errors))

def decode(path,sr):
    a=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-ac","1","-ar",str(sr),"-f","f32le","-"],timeout=30),dtype="<f4").copy()
    if len(a)<sr*.04 or not np.isfinite(a).all() or np.max(np.abs(a))<.002:raise ValueError("Invalid SFX "+str(path))
    return a
VENDOR=Path(__file__).resolve().with_name("assets")/"sfx"
def load_manifest():
    m=json.loads((VENDOR/"manifest.json").read_text(encoding="utf8"))
    if m.get("version")!=1:raise ValueError("Unsupported SFX manifest")
    return m
def member_bytes(entry,archives,manifest):
    """Vendored file first (sha256-checked). Archive download only as a fallback,
    and the downloaded member must match the same checksum. EVA_SFX_OFFLINE=1
    forbids the fallback entirely."""
    p=VENDOR/entry["path"]
    if p.exists():
        raw=p.read_bytes()
        if hashlib.sha256(raw).hexdigest()==entry["sha256"]:return raw,"vendored"
        print("SFX checksum mismatch, ignoring vendored copy:",entry["path"],flush=True)
    if os.getenv("EVA_SFX_OFFLINE")=="1":raise RuntimeError("Vendored SFX missing or corrupt and offline mode is on: "+entry["path"])
    key=entry["pack"]
    if key not in archives:
        pack=manifest["packs"][key]
        raw,_=archive_bytes(key,pack["download"],pack["source"]);archives[key]=zipfile.ZipFile(io.BytesIO(raw))
    raw=archives[key].read(entry["member"])
    if hashlib.sha256(raw).hexdigest()!=entry["sha256"]:raise RuntimeError("Downloaded SFX checksum mismatch: "+entry["member"])
    return raw,"download"
def prepare(directory,sr):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    manifest=load_manifest();archives={};bank={};origins={}
    byname={(e["pack"],Path(e["path"]).name.lower()):e for e in manifest["files"]}
    records=[{"pack":k,**v} for k,v in manifest["packs"].items()]
    for role,(pack,names) in CHOICES.items():
        bank[role]=[]
        for name in names:
            entry=byname.get((pack,name.lower()))
            if entry is None:continue
            raw,origin=member_bytes(entry,archives,manifest);origins[origin]=origins.get(origin,0)+1
            p=directory/(role+"-"+Path(entry["path"]).name);p.write_bytes(raw)
            a=decode(p,sr)
            active=np.flatnonzero(np.abs(a)>.012*np.max(np.abs(a)))
            if len(active):a=a[max(0,active[0]-sr//100):min(len(a),active[-1]+sr//20)]
            if len(a)<sr*.04:raise ValueError("SFX too short")
            a=a.astype(np.float32);a*=np.minimum(np.arange(len(a))/max(1,sr*.005),1);a*=np.minimum((len(a)-1-np.arange(len(a)))/max(1,sr*.015),1)
            bank[role].append(a)
            records.append({"role":role,"pack":pack,"file":entry["member"],"sha256":entry["sha256"],"origin":origin})
        if not bank[role]:raise RuntimeError("No verified audio for "+role)
    parts=[]
    for name in ("birds1.wav","birds2.wav","birds3.wav","birds4.wav","cricket1.wav"):
        entry=byname.get(("reemax",name))
        if entry is None:continue
        raw,origin=member_bytes(entry,archives,manifest);origins[origin]=origins.get(origin,0)+1
        p=directory/("ambient-"+name);p.write_bytes(raw)
        parts.append(decode(p,sr))
        records.append({"role":"ambience","pack":"reemax","file":entry["member"],"sha256":entry["sha256"],"origin":origin})
    if not parts:raise RuntimeError("No validated bird ambience")
    ambient=np.concatenate(parts)
    print("SFX roles verified:",{key:len(value) for key,value in bank.items()},"ambient seconds",len(ambient)/sr,"sources",origins,flush=True)
    (directory.parent/"sfx-credits.json").write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf8")
    (directory.parent/"sfx-attribution.txt").write_text("Sound package from Heroes of Hawks Haven by Tuomo Untinen (Reemax) — CC BY 3.0 https://creativecommons.org/licenses/by/3.0/ — https://opengameart.org/content/rpg-sound-package. Audio trimmed, looped, level-adjusted and mixed.\n50 RPG sound effects by Kenney — CC0 https://opengameart.org/content/50-rpg-sound-effects.\n",encoding="utf8")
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
    levels={"step":.14,"whoosh":.26,"impact":.30,"bell":.22,"magic":.25,"comedy":.16}
    for i,e in enumerate(events):
        role=e["asset"];a=peak(bank[role][i%len(bank[role])],levels[role])
        at=int(e["sample"]);m=min(n-at,len(a))
        if at<0 or m<=0:raise ValueError("SFX outside timeline")
        pan=e.get("pan",{"step":-.25,"whoosh":.30,"impact":-.15,"bell":0,"magic":0,"comedy":0}[role])
        fx[at:at+m,0]+=a[:m]*(1-pan);fx[at:at+m,1]+=a[:m]*(1+pan)
        e["played_samples"]=m
    v=np.asarray(voice,dtype=np.float64)
    active=np.abs(v)>.012
    if not active.any():raise ValueError("Silent narration")
    v*=min(3.,.14/max(float(np.sqrt(np.mean(v[active]**2))),1e-9))
    env=maximum_filter1d(np.abs(v),size=max(1,int(.14*sr)))
    # Effects stay audible under speech (was .14, which buried footsteps and swings).
    duck=uniform_filter1d(np.where(env>.018,.32,1.),size=max(1,int(.10*sr)))
    combined=v[:,None]+bed[:,None]*np.where(env>.018,.24,.7)[:,None]+fx*duck[:,None]
    combined*=min(1.,.85/max(float(np.max(np.abs(combined))),1e-9))
    return bed,fx,combined.astype(np.float32)
