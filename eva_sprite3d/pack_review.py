"""Validate rendered RGBA originals, add outline, create atlases and actual motion review."""
import argparse,json,hashlib,math
from pathlib import Path
from PIL import Image,ImageFilter,ImageDraw,ImageFont
VIEWS=["front","front_three_quarter","right","back","left"]
ACTIONS={"idle":1,"walk_armed":8,"slash":8}
SIZE=384
def save(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding="utf8")
def outlined(im):
    a=im.getchannel("A")
    outer=a.filter(ImageFilter.MaxFilter(5))
    base=Image.new("RGBA",im.size,(30,34,47,0));base.putalpha(outer)
    base.alpha_composite(im)
    return base
def validate(im,p):
    if im.mode!="RGBA" or im.size!=(SIZE,SIZE):raise ValueError("Unexpected sprite layout "+str(p))
    a=im.getchannel("A");b=a.getbbox()
    if not b or b[0]<4 or b[1]<4 or b[2]>SIZE-4 or b[3]>SIZE-4:raise ValueError("Empty or clipped sprite "+str(p)+" "+str(b))
    if a.getextrema()!=(0,255):raise ValueError("Missing transparency or opacity "+str(p))
    if b[3]-b[1]<SIZE*.4:raise ValueError("Sprite too small "+str(p))
def composite(dst,im,at):
    dst.paste(im,at,im.getchannel("A"))
def main():
    p=argparse.ArgumentParser();p.add_argument("--input",required=True);p.add_argument("--output",required=True);args=p.parse_args()
    root=Path(args.input);out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    loaded={};manifest={"schema":1,"style":"original chibi anime 2D sprites projected from 3D models; not pixel art","frame_size":[SIZE,SIZE],"views":VIEWS,"characters":{},"visual_approval":False,"limitations":"Lab: drawn sword throughout, no final environment or speech, no complete film yet."}
    for role in ("hero","girl"):
        data=json.loads((root/(role+".json")).read_text());records=data["frames"]
        if len(records)!=len(VIEWS)*sum(ACTIONS.values()):raise ValueError("Wrong frame count")
        expected={(v,a,i) for v in VIEWS for a,n in ACTIONS.items() for i in range(n)}
        found={(r["view"],r["action"],r["frame"]) for r in records}
        if found!=expected:raise ValueError("Incomplete frames")
        entry={"model":role+".blend","walk_distance_world_per_cycle":data["walk_distance_world_per_cycle"],"atlases":{}}
        for action,n in ACTIONS.items():
            atlas=Image.new("RGBA",(n*SIZE,len(VIEWS)*SIZE));meta=[]
            for row,v in enumerate(VIEWS):
                frames=sorted([r for r in records if r["view"]==v and r["action"]==action],key=lambda r:r["frame"]);hashes=set()
                for r in frames:
                    f=root/r["file"];im=Image.open(f);validate(im,f)
                    hashes.add(hashlib.sha256(im.tobytes()).hexdigest())
                    final=outlined(im);i=r["frame"];atlas.alpha_composite(final,(i*SIZE,row*SIZE))
                    loaded[(role,v,action,i)]=final
                    for key in ("anchor","right_hand","blade_tip"):
                        if not all(0<=v<SIZE for v in r[key]):raise ValueError("Out-of-frame marker "+str(r))
                    if action=="walk_armed" and not any(x["ground_contact"] for x in r["feet"]):raise ValueError("Walking with no planted foot")
                    meta.append({**r,"rect":[i*SIZE,row*SIZE,SIZE,SIZE]})
                if n>1 and len(hashes)<n-1:raise ValueError("Repeated animation frames "+role+v+action)
            name=role+"-"+action+".png";atlas.save(out/name)
            entry["atlases"][action]={"png":name,"sha256":hashlib.sha256((out/name).read_bytes()).hexdigest(),"frames":meta}
        manifest["characters"][role]=entry
    save(out/"sprite-manifest.json",manifest)
    # Five-view turnaround, actual original render frames. No illustrative mockup.
    card=Image.new("RGB",(5*300,2*345),"#f3ede5");d=ImageDraw.Draw(card)
    font=ImageFont.load_default(size=17)
    for row,role in enumerate(("hero","girl")):
        for col,v in enumerate(VIEWS):
            im=loaded[(role,v,"idle",0)].resize((300,300),Image.Resampling.LANCZOS)
            composite(card,im,(col*300,row*345))
            d.text((col*300+150,row*345+320),f"{'LIN' if role=='hero' else 'MEI'} / {v.replace('_',' ')}",font=font,fill="#353945",anchor="mm")
    card.save(out/"character-turnaround.png")
    # Large face comparison, rendered by Blender rather than enlarged sprite pixels.
    close=Image.new("RGB",(3*420,2*460),"#f3ede5");cd=ImageDraw.Draw(close)
    for row,role in enumerate(("hero","girl")):
        for col,view in enumerate(("front","three_quarter","profile")):
            raw=Image.open(root/(role+"-face-"+view+".png"))
            if raw.mode!="RGBA" or raw.size!=(512,512):raise ValueError("Missing full-resolution portrait")
            im=outlined(raw).resize((420,420),Image.Resampling.LANCZOS)
            composite(close,im,(col*420,row*460))
            cd.text((col*420+210,row*460+437),f"{'LIN' if role=='hero' else 'MEI'} / {view}",font=font,fill="#353945",anchor="mm")
    close.save(out/"face-detail-review.png")
    # A GIF preview shows both actual animated characters at three-quarter view.
    # Fixed origin, no rescaling individual poses; motion shown in place intentionally.
    frames=[];durations=[]
    for action,repeats in (("walk_armed",3),("slash",3)):
        for _ in range(repeats):
            for i in range(ACTIONS[action]):
                im=Image.new("RGB",(800,440),"#e7e2d9");d=ImageDraw.Draw(im)
                for col,role in enumerate(("hero","girl")):
                    composite(im,loaded[(role,"front_three_quarter",action,i)],(col*400+8,8))
                d.text((400,416),action.replace("_"," ").upper()+"  /  EVA 3D SPRITE LAB",font=font,fill="#353945",anchor="mm")
                frames.append(im);durations.append(125 if action=="walk_armed" else 90)
    frames[0].save(out/"motion-review.gif",save_all=True,append_images=frames[1:],duration=durations,loop=0,disposal=2,optimize=False)
    save(out/"qa-report.json",{"status":"passed","verified_original_frames":len(loaded),"atlases":6,"frame_size":[SIZE,SIZE],"transparent":True,"clipping_check":True,"distinct_frame_check":True,"anchor_and_contact_check":True,"visual_approval":False,"note":"Automated raster and metadata tests only; no subjective style approval."})
    print("Sprite QA:",len(loaded),"frames, six atlases, original turnaround and motion GIF")
if __name__=="__main__":main()
