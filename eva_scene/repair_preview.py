"""Actual production-renderer acceptance excerpt; synthetic timing, no TTS."""
import argparse,json,subprocess
from pathlib import Path
import numpy as np
from PIL import Image
from render_scene import (background,draw_frame,preview_timeline,load_director,load_environments,load_effects,
                          duel_story,validate_acting,UNIT,FPS,W,H)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",required=True);a=ap.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    root=Path(__file__).parent;doc=json.loads((root/"scene.json").read_text(encoding="utf8"))
    lines,starts,ends=preview_timeline(doc)
    director=load_director(lines,starts,doc["characters"])
    env=load_environments(doc);effects=load_effects(doc,lines,starts);story=duel_story(starts,lines)
    acting=validate_acting(json.loads((root/"acting_cues.json").read_text(encoding="utf8")),lines,doc["characters"])
    voice=np.zeros(ends[-1]*UNIT,np.float32);base=background()
    # Three separate shots in the same short film, at native frame rate.
    ranges=[("arrival",starts[0],starts[0]+120),("duel",starts[10],starts[15]),("departure",starts[-2],ends[-1])]
    picks=[]
    for name,start,end in ranges:
        p=subprocess.Popen(["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-an","-c:v","libx264","-threads","2","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",str(out/(name+".mp4"))],stdin=subprocess.PIPE)
        try:
            for f in range(start,end):
                im=draw_frame(base,f/FPS,lines,starts,ends,[],voice,story,acting,director,env,effects)
                if f in (start+8,(start+end)//2,end-8):picks.append(im.resize((640,360),Image.Resampling.LANCZOS))
                p.stdin.write(im.tobytes())
            p.stdin.close()
            if p.wait()!=0:raise RuntimeError("Acceptance encode failed")
        finally:
            if p.poll() is None:p.kill();p.wait()
            if not p.stdin.closed:p.stdin.close()
    sheet=Image.new("RGB",(1920,1080))
    for i,img in enumerate(picks):sheet.paste(img,(i%3*640,i//3*360))
    sheet.save(out/"actual-scene-contact-sheet.png")
    (out/"review.json").write_text(json.dumps({"build":"see Actions","visual_approval":False,"audio":False,"timing":"synthetic preview, not final dialogue timing","ranges":ranges,"fps":FPS},indent=2))
if __name__=="__main__":main()
