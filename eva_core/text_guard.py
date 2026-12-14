"""Fail closed if a rendered string contains an unsupported glyph."""
from functools import lru_cache
from pathlib import Path
import subprocess
import unicodedata

def subtitle(name,dialogue):
    # No decorative separator: some Thai fonts do not contain Latin pipe glyphs.
    return unicodedata.normalize("NFC",name+"  "+dialogue)

def parse_charset(raw):
    ranges=[]
    for token in raw.split():
        a,sep,b=token.partition("-")
        ranges.append((int(a,16),int(b,16) if sep else int(a,16)))
    if not ranges:raise ValueError("Font has no readable character coverage")
    return tuple(ranges)

@lru_cache(maxsize=16)
def coverage(path):
    if not Path(path).is_file():raise FileNotFoundError(path)
    raw=subprocess.check_output(["fc-query","--format=%{charset}",str(path)],text=True)
    return parse_charset(raw)

def missing(text,ranges):
    return sorted({ord(c) for c in text if not any(a<=ord(c)<=b for a,b in ranges)})

def select_font(text,paths):
    for path in paths:
        if Path(path).is_file() and not missing(text,coverage(path)):
            return path
    detail=[]
    for path in paths:
        if Path(path).is_file():
            detail.append(Path(path).name+": "+",".join(f"U+{n:04X}" for n in missing(text,coverage(path))))
    raise ValueError("Unsupported subtitle glyphs; no suitable font for "+repr(text)+" ("+"; ".join(detail)+")")
