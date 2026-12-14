"""Content-addressed speech cache; source ASR is always rerun on reused audio."""
import hashlib,json,os,importlib.metadata
from pathlib import Path
import numpy as np
from voice_registry import VOICES
def cache_key(text,voice,sr):
    data={"schema":2,"text":text,"voice":voice,"engine":VOICES[voice],"sr":sr,
          "package":importlib.metadata.version("PyThaiTTS"),
          "model_epoch":os.getenv("EVA_MODEL_EPOCH","2026-12-14-v1")}
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
class SpeechCache:
    def __init__(self,path):
        self.path=Path(path);self.path.mkdir(parents=True,exist_ok=True)
        self.hits=self.misses=0
    def load(self,key,sr):
        p=self.path/(key+".npy");h=self.path/(key+".sha256")
        if p.exists() and h.exists():
            try:
                raw=p.read_bytes()
                if hashlib.sha256(raw).hexdigest()!=h.read_text().strip():raise ValueError("Checksum")
                a=np.load(p,allow_pickle=False)
                if a.dtype!=np.float32 or a.ndim!=1 or not 6000<=len(a)<=20*sr or not np.isfinite(a).all() or np.max(np.abs(a))<.005:raise ValueError("Invalid speech")
                self.hits+=1;return a
            except (OSError,ValueError):self.invalidate(key)
        self.misses+=1;return None
    def invalidate(self,key):
        for ext in (".npy",".sha256"):(self.path/(key+ext)).unlink(missing_ok=True)
    def save(self,key,a):
        p=self.path/(key+".npy");temp=self.path/(key+".tmp")
        with temp.open("wb") as f:np.save(f,np.asarray(a,dtype=np.float32),allow_pickle=False)
        digest=hashlib.sha256(temp.read_bytes()).hexdigest()
        temp.replace(p)
        h=self.path/(key+".sha256");h.write_text(digest)
