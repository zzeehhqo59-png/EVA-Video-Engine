"""One-time maintainer import from reviewed creator pages.
Normal builds never run this script. No credentials are read by Python.
Only exact, allowlisted ZIP basenames; never extract arbitrary ZIP paths.
"""
import hashlib,io,json,re,subprocess,sys,tempfile,urllib.request,zipfile,html,os
from pathlib import Path
from urllib.parse import urljoin,urlparse,unquote
ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/"assets"/"sfx"
PACKS=[
 ("kenney-rpg","Kenney","CC0-1.0","https://kenney.nl/assets/rpg-audio",
  "https://opengameart.org/sites/default/files/RPGsounds_Kenney.zip",["RPGsounds_Kenney.zip","kenney_rpg-audio.zip"]),
 ("reemax","Tuomo Untinen (Reemax) — Heroes of Hawks Haven","CC-BY-3.0","https://opengameart.org/content/rpg-sound-package",
  "https://opengameart.org/sites/default/files/soundpack.zip",["soundpack.zip"]),
 ("starninjas-blade","StarNinjas","CC0-1.0","https://opengameart.org/content/20-sword-sound-effects-attacks-and-clashes",
  "https://opengameart.org/sites/default/files/sword_-_starninjas_1.zip",["sword_-_starninjas_1.zip","sword_-_starninjas.zip"]),
 ("starninjas-clash","StarNinjas","CC0-1.0","https://opengameart.org/content/20-sword-sound-effects-attacks-and-clashes",
  "https://opengameart.org/sites/default/files/sword_clash_-_starninjas_0.zip",["sword_clash_-_starninjas_0.zip","sword_clash_-_starninjas.zip"]),
 ("artisticdude","artisticdude","CC0-1.0","https://opengameart.org/content/swishes-sound-pack",
  "https://opengameart.org/sites/default/files/swishes.zip",["swishes.zip"]),
 ("rubberduck","rubberduck","CC0-1.0","https://opengameart.org/content/100-cc0-sfx",
  "https://opengameart.org/sites/default/files/100-CC0-SFX.zip",["100-CC0-SFX.zip"]),
 ("kenney-impact","Kenney","CC0-1.0","https://kenney.nl/assets/impact-sounds",
  "https://kenney.nl/media/pages/assets/impact-sounds/87b4ddecda-1677589768/kenney_impact-sounds.zip",["kenney_impact-sounds.zip"]),
]
LICENSE_URL={"CC0-1.0":"https://creativecommons.org/publicdomain/zero/1.0/","CC-BY-3.0":"https://creativecommons.org/licenses/by/3.0/"}
def get(url,limit=32*1024*1024):
    if urlparse(url).scheme!="https" or urlparse(url).hostname not in ("opengameart.org","kenney.nl","www.kenney.nl"):raise ValueError("Unapproved download host")
    req=urllib.request.Request(url,headers={"User-Agent":"EVA-Video-Engine/1.0 licensed asset import"})
    with urllib.request.urlopen(req,timeout=30) as r:
        if urlparse(r.url).hostname not in ("opengameart.org","kenney.nl","www.kenney.nl"):raise ValueError("Unexpected redirect")
        raw=r.read(limit+1)
    if len(raw)>limit:raise ValueError("Download too large")
    return raw
def get_zip(page,url,names):
    # The public page title can omit Drupal's uploaded-file suffix.
    # Prefer the documented current files, then explicitly allowed basenames.
    candidates=[url];errors=[]
    allowed={n.lower() for n in names}
    cache=Path(os.getenv("EVA_SFX_IMPORT_CACHE",str(Path.home()/".cache/eva-sfx-import")))
    cache.mkdir(parents=True,exist_ok=True)
    if urlparse(url).hostname=="opengameart.org":
        candidates.extend(urljoin(url,n) for n in names if urljoin(url,n) not in candidates)
    def try_archive(candidate):
        path=cache/(hashlib.sha256(candidate.encode()).hexdigest()+".zip")
        if path.exists():
            raw=path.read_bytes()
            if zipfile.is_zipfile(io.BytesIO(raw)):
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    if z.testzip() is None:
                        print("Reusing verified archive",candidate,len(raw),flush=True)
                        return raw,candidate
            path.unlink()
        raw=get(candidate)
        if not zipfile.is_zipfile(io.BytesIO(raw)):raise ValueError("Not a zip")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(m.file_size for m in z.infolist())>100*1024*1024:raise ValueError("Archive expanded size exceeds limit")
            if z.testzip() is not None:raise ValueError("ZIP CRC mismatch")
        path.write_bytes(raw)
        print("Verified archive",candidate,len(raw),flush=True)
        return raw,candidate
    attempted=set()
    def attempt():
        for candidate in candidates:
            if candidate in attempted:continue
            attempted.add(candidate)
            try:return try_archive(candidate)
            except Exception as e:
                errors.append(f"{candidate}: {e}")
                print("Archive candidate failed:",errors[-1],flush=True)
        return None
    result=attempt()
    if result:return result
    pages=[page]
    if "20-sword-sound-effects-attacks-and-clashes" in page:
        pages.append("https://opengameart.org/node/122900")
    for source in pages:
        try:
            markup=get(source,2*1024*1024).decode("utf8","replace")
            for link in re.findall(r"""(?:href|data-url|data-download)\s*=\s*["']([^"']+)["']""",markup,re.I):
                full=urljoin(source,html.unescape(link))
                if Path(unquote(urlparse(full).path)).name.lower() in allowed and full not in candidates:
                    candidates.append(full)
        except Exception as e:errors.append(f"{source}: {e}")
        result=attempt()
        if result:return result
    raise RuntimeError("Could not import "+page+": "+"; ".join(errors))
def roles(pack,name):
    stem=Path(name).stem.lower()
    if stem=="ring":return []
    if pack=="kenney-rpg":
        if re.search(r"footstep|^step",stem):return ["step"]
        if re.search(r"cloth|leather",stem):return ["cloth"]
        if re.search(r"metal|sword|knife",stem):return ["blade"]
        return ["library"]
    if pack=="reemax":
        if re.match(r"birds|cricket|stream|water-wave|fireplace",stem):return ["ambience"]
        if stem in ("hit","smith1","smith2"):return ["impact"]
        if stem=="swing":return ["library"] # replaced by dedicated swishes
        if stem in ("frost","levelup","teleport","flames","smite","shock","waterspell","darkness","cursespell"):return ["magic"]
        if stem=="picklock-fail":return ["comedy"]
        return ["library"]
    if pack=="starninjas-blade":return ["blade"]
    if pack=="starninjas-clash":return ["clash"]
    if pack=="artisticdude":return ["whoosh"]
    if pack=="rubberduck":
        if "gong" in stem:return ["gong"]
        if "wood" in stem or "hit" in stem:return ["impact"]
        if "plop" in stem or "spring" in stem:return ["comedy"]
        return ["library"]
    if pack=="kenney-impact":
        if re.search(r"metal|plate",stem):return ["metal"]
        if re.search(r"punch|plank|wood|soft",stem):return ["impact"]
        return ["library"]
    raise ValueError(pack)
def main():
    if DEST.exists():raise SystemExit("Asset library exists; refusing to overwrite")
    manifest={"version":1,"sources":{},"assets":[]}
    total=0
    with tempfile.TemporaryDirectory(dir=ROOT) as d:
        stage=Path(d)/"sfx";stage.mkdir()
        for pack,creator,license_id,page,url,names in PACKS:
            raw,download=get_zip(page,url,names)
            manifest["sources"][pack]={"creator":creator,"license":license_id,"license_url":LICENSE_URL[license_id],"source":page,"download":download,"archive_sha256":hashlib.sha256(raw).hexdigest()}
            count=0
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                for member in sorted(z.infolist(),key=lambda x:x.filename.lower()):
                    filename=Path(member.filename).name
                    if member.is_dir() or "__MACOSX" in member.filename or filename.startswith(".") or Path(filename).suffix.lower() not in (".wav",".ogg",".mp3",".flac"):continue
                    tags=roles(pack,filename)
                    if not tags:continue
                    if member.file_size>8*1024*1024:raise ValueError("Unexpectedly large audio file")
                    data=z.read(member)
                    key=re.sub(r"[^a-z0-9._-]+","_",filename.lower())
                    if not key:raise ValueError("Invalid file")
                    relative=Path(pack)/key;target=stage/relative;target.parent.mkdir(parents=True,exist_ok=True)
                    if target.exists():
                        if target.read_bytes()==data:continue
                        raise ValueError("Duplicate basename: "+filename)
                    target.write_bytes(data)
                    # Confirm actual playable media, not a ZIP member with a misleading extension.
                    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","a:0","-show_entries","stream=codec_name:format=duration","-of","json",str(target)],timeout=15))
                    duration=float(info["format"]["duration"])
                    if not info["streams"] or not .04<=duration<=120:raise ValueError("Invalid duration "+str(relative))
                    manifest["assets"].append({"path":relative.as_posix(),"pack":pack,"original_member":member.filename,"roles":tags,"seconds":round(duration,4),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
                    total+=len(data);count+=1
                    if total>40*1024*1024 or len(manifest["assets"])>500:raise ValueError("Asset budget exceeded")
            if count==0:raise ValueError("Empty pack "+pack)
            print(pack,count,"audio files",flush=True)
        manifest["assets"].sort(key=lambda x:(x["pack"],x["path"]))
        (stage/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
        text="# SFX attribution and redistribution\n\nOriginal files redistributed under their individual licenses. See manifest.json for per-file provenance and SHA-256. Playback may trim, fade, resample, loop and mix clips. No claim of exclusive ownership.\n\n"
        for pack,src in manifest["sources"].items():
            text+=f"- {pack}: {src['creator']}; [{src['license']}]({src['license_url']}); [source]({src['source']}). Original archive SHA-256: {src['archive_sha256']}\n"
        (stage/"ATTRIBUTION.md").write_text(text,encoding="utf8")
        DEST.parent.mkdir(parents=True,exist_ok=True);stage.rename(DEST)
    print("Imported",len(manifest["assets"]),"files",total,"bytes",flush=True)
if __name__=="__main__":main()
