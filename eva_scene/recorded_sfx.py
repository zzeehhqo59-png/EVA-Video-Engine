"""Download original CC0 packs and mix curated recordings; no synth fallback."""
import hashlib, io, json, re, subprocess, urllib.request, zipfile, os, html
from urllib.parse import urljoin, unquote, urlparse
from pathlib import Path
import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

PACKS={
 "rpg":("https://opengameart.org/sites/default/files/rpg_sound_pack.zip","https://opengameart.org/content/rpg-sound-pack","artisticdude"),
 "kenney":("https://kenney.nl/media/pages/assets/rpg-audio/8e99002d76-1677590336/kenney_rpg-audio.zip","https://kenney.nl/assets/rpg-audio","Kenney"),
 "impact":("https://kenney.nl/media/pages/assets/impact-sounds/87b4ddecda-1677589768/kenney_impact-sounds.zip","https://kenney.nl/assets/impact-sounds","Kenney"),
}
CHOICES={
 "step":("kenney",("footstep00.ogg","footstep04.ogg","footstep08.ogg")),
 "whoosh":("rpg",("swing.wav","swing2.wav","swing3.wav")),
 "impact":("impact",("impactMetal_heavy_001.ogg","impactMetal_light_003.ogg")),
 "bell":("rpg",("metal-ringing.wav",)),
 "magic":("rpg",("spell.wav","magic1.wav")),
 "comedy":("rpg",("interface1.wav",)),
}
# ambience original: CC0 field recording / ambient soundscape
AMBIENCE=("https://opengameart.org/sites/default/files/Birds%20and%20Wind%20-%20Ambient.ogg","https://opengameart.org/content/birds-and-wind-ambient-birds-wind-and-synth","Spring Spring (bird recordings: isaiah658, syncopika, pauliuw)")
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
def prepare(directory,sr):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    records=[]; archives={};bank={}
    for key,(url,page,author) in PACKS.items():
        raw,url=archive_bytes(key,url,page);archives[key]=zipfile.ZipFile(io.BytesIO(raw))
        records.append({"pack":key,"download":url,"source":page,"creator":author,"license":"CC0-1.0","sha256":hashlib.sha256(raw).hexdigest()})
    for role,(pack,names) in CHOICES.items():
        archive=archives[pack]
        index={Path(n).name.lower():n for n in archive.namelist() if not n.startswith("__MACOSX/")}
        bank[role]=[]
        for name in names:
            if name.lower() not in index:continue
            member=index[name.lower()];raw=archive.read(member);p=directory/(role+"-"+Path(member).name);p.write_bytes(raw)
            a=decode(p,sr)
            active=np.flatnonzero(np.abs(a)>.012*np.max(np.abs(a)))
            if len(active):a=a[max(0,active[0]-sr//100):min(len(a),active[-1]+sr//20)]
            if len(a)<sr*.04:raise ValueError("SFX too short")
            a=a.astype(np.float32);a*=np.minimum(np.arange(len(a))/max(1,sr*.005),1);a*=np.minimum((len(a)-1-np.arange(len(a)))/max(1,sr*.015),1)
            bank[role].append(a)
            records.append({"role":role,"pack":pack,"file":member,"sha256":hashlib.sha256(raw).hexdigest()})
        if not bank[role]:raise RuntimeError("No verified audio for "+role+"; archive files: "+str(sorted(index)[:150]))
    url,page,author=AMBIENCE
    cache=Path(os.getenv("EVA_SFX_CACHE",".eva-cache/sfx"));cache.mkdir(parents=True,exist_ok=True)
    cached=cache/"ambience.ogg"
    try:raw=cached.read_bytes() if cached.exists() else get(url)
    except Exception:
        # Resolve original file link from the source page, not an unrelated substitute.
        from urllib.parse import urljoin, unquote
        html=get(page).decode("utf8","replace")
        candidates=[urljoin(page,x) for x in re.findall(r'href="([^"]+)"',html) if unquote(x).lower().endswith("birds and wind - ambient.ogg")]
        if not candidates:raise RuntimeError("CC0 ambience file unavailable")
        url=candidates[0];raw=get(url)
    p=directory/"ambience.ogg";p.write_bytes(raw);ambient=decode(p,sr)
    if not cached.exists():cached.write_bytes(raw)
    records.append({"role":"ambience","download":url,"source":page,"creator":author,"license":"CC0-1.0","sha256":hashlib.sha256(raw).hexdigest()})
    (directory.parent/"sfx-credits.json").write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf8")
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
        pan={"step":-.25,"whoosh":.30,"impact":-.15,"bell":0,"magic":0,"comedy":0}[role]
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
