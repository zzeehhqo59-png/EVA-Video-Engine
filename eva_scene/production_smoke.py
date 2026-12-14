"""Encode real scene frames with test-only tones; prove resume and corrupt repair.
This output is intentionally not a dubbed movie or an approved production.
"""
import argparse,json,subprocess,wave,math
from pathlib import Path
import numpy as np
from PIL import Image
from production import render_segmented,plan_segments,make_key,atomic_json
from render_scene import background,draw_frame,preview_timeline,load_director,load_environments,load_effects,duel_story,credit_frame,validate_acting,UNIT,FPS,SR

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",required=True);args=ap.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    doc=json.loads(Path(__file__).with_name("scene.json").read_text(encoding="utf8"))
    lines,starts,ends=preview_timeline(doc)
    director=load_director(lines,starts,doc["characters"]);env=load_environments(doc)
    fx=load_effects(doc,lines,starts)
    acting=validate_acting(json.loads(Path(__file__).with_name("acting_cues.json").read_text(encoding="utf8")),lines,doc["characters"])
    story=duel_story(starts,lines);base=background();voice=np.zeros(ends[-1]*UNIT,np.float32)
    # 3 seconds across a real beat boundary, plus a one-second test credit page.
    offset=starts[11]-24;total=96
    def frame_at(f):
        im=credit_frame(0) if f>=72 else draw_frame(base,(offset+f)/FPS,lines,starts,ends,[],voice,story,acting,director,env,fx)
        return im.resize((320,180),Image.Resampling.LANCZOS)
    segments=plan_segments(total,[24,48,72],24)
    def state_at(f):return story.snapshot(offset+min(f,72))
    audio=out/"test-only.wav"
    n=total*UNIT;signal=np.zeros(n,np.float32)
    # Isolated tones straddle each video boundary, to detect gaps or sample drift.
    for sec,hz in ((.86,440),(1.86,550),(2.86,660)):
        start=round(sec*SR);length=round(.28*SR);t=np.arange(length)/SR
        signal[start:start+length]=.25*np.sin(2*np.pi*hz*t)*np.sin(np.pi*np.arange(length)/length)**2
    with wave.open(str(audio),"wb") as w:
        w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR)
        w.writeframes(np.repeat((signal*32767).astype("<i2")[:,None],2,axis=1).tobytes())
    key=make_key({"smoke":1,"offset":offset,"frames":total},[audio,Path(__file__)])
    cache=out/"chunks";target=out/"segmented-test-not-final.mp4"
    first,_=render_segmented(cache,key,segments,frame_at,audio,target,320,180,FPS,state_at)
    second,_=render_segmented(cache,key,segments,frame_at,audio,target,320,180,FPS,state_at)
    if second["reused"]!=len(segments) or second["rendered"]!=0:raise RuntimeError("Resume failed")
    damaged=cache/key/"part-00001.mp4";damaged.write_bytes(b"deliberately damaged smoke checkpoint")
    third,_=render_segmented(cache,key,segments,frame_at,audio,target,320,180,FPS,state_at)
    if third["rendered"]!=1 or third["reused"]!=len(segments)-1:raise RuntimeError("Selective repair failed")
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(target),"-f","null","-"],check=True)
    decoded=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(target),"-map","0:a:0","-ac","1","-ar",str(SR),"-f","f32le","-"]),dtype="<f4")
    if len(decoded)<n:raise RuntimeError("Decoded test audio truncated")
    correlations=[]
    for sec in (.86,1.86,2.86):
        l=round(sec*SR);r=l+round(.28*SR)
        corr=float(np.corrcoef(decoded[l:r],signal[l:r])[0,1]);correlations.append(corr)
        if not math.isfinite(corr) or corr<.98:raise RuntimeError("Audio changed across chunk boundary")
    atomic_json(out/"smoke-report.json",{"status":"passed","synthetic_audio":True,"approved_movie":False,"first_render":first["rendered"],"first_reused":first["reused"],"resume_reused":second["reused"],"repair_rendered":third["rendered"],"repair_reused":third["reused"],"frame_count":total,"duration_seconds":total/FPS,"audio_boundary_correlations":correlations,"segments":third["segments"]})
    # Keep only test result, not duplicate chunk artifacts or the synthetic WAV.
    import shutil
    shutil.rmtree(cache);audio.unlink()
    print("Segment smoke passed: all chunks reused, exactly one damaged chunk repaired, audio boundaries verified",flush=True)
if __name__=="__main__":main()
