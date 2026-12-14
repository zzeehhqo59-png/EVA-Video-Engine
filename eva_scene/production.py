"""Resumable, audio-first segment encoder and chapter planner.
Segments use absolute frame indices. Audio is muxed once, after joining video.
Only fully verified and hash-matched chunks are reused.
"""
import hashlib,json,math,os,re,subprocess,shutil
from dataclasses import dataclass,asdict
from pathlib import Path
from fractions import Fraction

def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def file_digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for data in iter(lambda:f.read(1024*1024),b""):h.update(data)
    return h.hexdigest()
def atomic_json(path,data):
    path=Path(path);tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8");tmp.replace(path)
def probe(path):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))
def run(*args):subprocess.run([str(x) for x in args],check=True)
@dataclass(frozen=True)
class Segment:
    index:int
    start:int
    end:int
    @property
    def frames(self):return self.end-self.start
def plan_segments(total,cuts=(),max_frames=480):
    if type(total) is not int or total<1 or type(max_frames) is not int or max_frames<1:raise ValueError("Invalid render length")
    cuts=list(cuts)
    if any(type(c) is not int or not 0<c<total for c in cuts):raise ValueError("Invalid segment cut")
    out=[];start=0
    for end in sorted(set(cuts+[total])):
        while start<end:
            stop=min(end,start+max_frames)
            out.append(Segment(len(out),start,stop));start=stop
    return out

def chapter_plan(chapters,fps=24,budget_seconds=3600):
    """Plan independently authored chapters with explicit state boundaries.
    Duration is the sum of actual frame counts, never forced padding."""
    if type(fps) is not int or fps<1 or type(budget_seconds) is not int or not 1<=budget_seconds<=3600:
        raise ValueError("Invalid film budget")
    if not chapters:raise ValueError("Missing chapters")
    seen=set();out=[];start=0;previous=None
    for ch in chapters:
        if not isinstance(ch,dict) or set(ch)!={"id","frames","initial_state","final_state"}:raise ValueError("Invalid chapter")
        id=ch["id"];n=ch["frames"]
        if not isinstance(id,str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}",id) or id in seen or type(n) is not int or n<=0:raise ValueError("Invalid chapter ID or duration")
        if not isinstance(ch["initial_state"],dict) or not isinstance(ch["final_state"],dict):raise ValueError("Missing story state")
        incoming=digest(ch["initial_state"]);outgoing=digest(ch["final_state"])
        if previous is not None and incoming!=previous:raise ValueError("Story continuity mismatch before "+id)
        if start+n>budget_seconds*fps:raise ValueError("Film exceeds approved duration budget")
        out.append({"id":id,"start_frame":start,"end_frame":start+n,"initial_state_sha256":incoming,"final_state_sha256":outgoing})
        previous=outgoing;seen.add(id);start+=n
    return {"fps":fps,"total_frames":start,"duration_seconds":start/fps,"chapters":out}

def make_key(settings,files=()):
    data={"schema":1,"settings":settings,"files":[(str(Path(p).name),file_digest(p)) for p in files]}
    return digest(data)
def check_video(path,frames,w,h,fps,audio=False):
    info=probe(path);vs=[s for s in info["streams"] if s["codec_type"]=="video"];au=[s for s in info["streams"] if s["codec_type"]=="audio"]
    if len(vs)!=1 or len(au)!=int(audio):raise ValueError("Unexpected stream layout")
    v=vs[0];seconds=frames/fps
    if v["codec_name"]!="h264" or v["width"]!=w or v["height"]!=h or v.get("pix_fmt")!="yuv420p" or int(v.get("nb_frames","0"))!=frames:
        raise ValueError("Video checkpoint stream mismatch")
    if abs(float(v["duration"])-seconds)>.06 or abs(float(Fraction(v["avg_frame_rate"]))-fps)>.15:
        raise ValueError("Video duration or FPS mismatch")
    if audio:
        if au[0].get("codec_name")!="aac" or int(au[0].get("channels",0))!=2 or abs(float(au[0]["duration"])-seconds)>.08:
            raise ValueError("Audio stream mismatch")
    return info
def encode_chunk(path,seg,frame_at,w,h,fps):
    path=Path(path);tmp=path.with_suffix(".partial.mp4");tmp.unlink(missing_ok=True)
    p=subprocess.Popen(["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r",str(fps),"-i","-","-an","-c:v","libx264","-threads","4","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-g",str(2*fps),"-keyint_min",str(fps),"-sc_threshold","0","-bf","0","-video_track_timescale","24000",str(tmp)],stdin=subprocess.PIPE)
    try:
        for f in range(seg.start,seg.end):
            im=frame_at(f)
            if im.mode!="RGB" or im.size!=(w,h):raise ValueError("Invalid rendered frame")
            p.stdin.write(im.tobytes())
        p.stdin.close()
        if p.wait()!=0:raise RuntimeError("Chunk encoder failed")
        check_video(tmp,seg.frames,w,h,fps)
        tmp.replace(path)
    finally:
        if p.poll() is None:p.kill();p.wait()
        if p.stdin and not p.stdin.closed:p.stdin.close()
        tmp.unlink(missing_ok=True)
def concat_quote(path):
    s=str(Path(path).resolve())
    if "\n" in s or "\r" in s:raise ValueError("Invalid concat filename")
    return "'"+s.replace("'","'\\''")+"'"
def join_chunks(paths,segments,audio,target,w,h,fps):
    target=Path(target);tmp=target.with_suffix(".partial.mp4");listing=target.with_suffix(".ffconcat")
    target.parent.mkdir(parents=True,exist_ok=True);tmp.unlink(missing_ok=True)
    lines=["ffconcat version 1.0"]
    for path,seg in zip(paths,segments):
        lines.extend(["file "+concat_quote(path),f"duration {seg.frames/fps:.12f}"])
    listing.write_text("\n".join(lines)+"\n",encoding="utf8")
    total=segments[-1].end
    try:
        run("ffmpeg","-y","-v","error","-f","concat","-safe","0","-i",listing,"-i",audio,"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-ar","48000","-ac","2","-b:a","160k","-movflags","+faststart","-t",f"{total/fps:.12f}",tmp)
        info=check_video(tmp,total,w,h,fps,True)
        tmp.replace(target);return info
    finally:
        listing.unlink(missing_ok=True);tmp.unlink(missing_ok=True)

def render_segmented(cache,key,segments,frame_at,audio,target,w,h,fps,state_at=None):
    if not re.fullmatch(r"[a-f0-9]{64}",key):raise ValueError("Invalid checkpoint key")
    if w%2 or h%2 or min(w,h,fps)<1 or not segments:raise ValueError("Invalid encoding settings")
    if any(s.index!=i or s.frames<=0 or s.start!=(segments[i-1].end if i else 0) for i,s in enumerate(segments)):raise ValueError("Discontinuous segments")
    root=Path(cache)/key;root.mkdir(parents=True,exist_ok=True)
    report={"key":key,"fps":fps,"resolution":[w,h],"segments":[],"total_frames":segments[-1].end,"reused":0,"rendered":0,"complete":False}
    paths=[];previous=None
    for seg in segments:
        start=digest(state_at(seg.start)) if state_at else None;end=digest(state_at(seg.end)) if state_at else None
        if previous is not None and previous!=start:raise ValueError("Segment boundary continuity mismatch")
        previous=end
        p=root/f"part-{seg.index:05d}.mp4";meta=p.with_suffix(".json")
        expected={**asdict(seg),"start_state":start,"end_state":end}
        reusable=False
        if p.is_file() and meta.is_file():
            try:
                saved=json.loads(meta.read_text(encoding="utf8"))
                if all(saved.get(k)==v for k,v in expected.items()) and saved.get("sha256")==file_digest(p):
                    check_video(p,seg.frames,w,h,fps);reusable=True
            except (OSError,ValueError,KeyError,subprocess.SubprocessError):pass
        if not reusable:
            p.unlink(missing_ok=True);meta.unlink(missing_ok=True)
            encode_chunk(p,seg,frame_at,w,h,fps)
            atomic_json(meta,{**expected,"sha256":file_digest(p)})
        report["reused" if reusable else "rendered"]+=1
        report["segments"].append({**expected,"sha256":file_digest(p),"reused":reusable})
        paths.append(p);atomic_json(root/"progress.json",report)
        print("Chunk",seg.index+1,"/",len(segments),"reused" if reusable else "rendered",seg.start,seg.end,flush=True)
    info=join_chunks(paths,segments,audio,target,w,h,fps)
    report["complete"]=True;report["output_sha256"]=file_digest(target)
    atomic_json(root/"progress.json",report)
    return report,info
