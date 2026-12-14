"""Shared voice registry for EVA; model/data commercial rights not yet certified."""
from functools import lru_cache
import math
VOICES={
    "thai_som":"fastthaig2p",
    "newvoice_female":"makham",
    "newvoice_male":"makham",
    "th_f_1":"vachana","th_f_2":"vachana",
    "th_m_1":"vachana","th_m_2":"vachana",
}
@lru_cache(maxsize=3)
def get_model(engine):
    from pythaitts import TTS
    return TTS(pretrained=engine)

def synthesize(spoken_text, voice, filename):
    if voice not in VOICES:
        raise ValueError(f"Unknown voice: {voice}")
    if not isinstance(spoken_text,str) or not spoken_text.strip():
        raise ValueError("Empty spoken text")
    get_model(VOICES[voice]).tts(spoken_text,speaker_idx=voice,filename=str(filename))

def validate_manifest(doc):
    """Validate stable character assignment and dialogue/SFX cue references."""
    if doc.get("version")!=1 or not isinstance(doc.get("characters"),dict):
        raise ValueError("Expected version 1 and a character registry")
    chars=doc["characters"]
    for key,voice in chars.items():
        if not isinstance(key,str) or not key or voice not in VOICES:
            raise ValueError("Invalid character or voice")
    if chars.get("narrator")!="thai_som":
        raise ValueError("Narrator must remain Thai Som")
    scenes=doc.get("scenes")
    if not isinstance(scenes,list) or not scenes:
        raise ValueError("No scenes")
    seen=set()
    for scene in scenes:
        sid=scene.get("id")
        if not isinstance(sid,str) or not sid or sid in seen:
            raise ValueError("Invalid or duplicate scene id")
        seen.add(sid)
        lines=scene.get("dialogue",[])
        if not isinstance(lines,list):
            raise ValueError("Dialogue must be a list")
        line_ids=set()
        for line in lines:
            lid=line.get("id")
            if not isinstance(lid,str) or not lid or lid in line_ids or line.get("character") not in chars:
                raise ValueError("Invalid dialogue identity or character")
            line_ids.add(lid)
            for key in ("display_text","spoken_text"):
                if not isinstance(line.get(key),str) or not line[key].strip():
                    raise ValueError("Missing dialogue text")
        for cue in scene.get("sfx",[]):
            offset=cue.get("offset_seconds",0)
            if cue.get("after_line") not in line_ids or not isinstance(cue.get("asset"),str) or not cue["asset"].strip() or not isinstance(offset,(float,int)) or not math.isfinite(offset) or offset<0:
                raise ValueError("Invalid SFX cue")
    return doc
