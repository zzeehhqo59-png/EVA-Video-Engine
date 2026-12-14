"""Sample-aligned mixing and independent physical narration checks."""
import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

def mix_aligned(voice, bed, sr):
    """Mix at the original sample rate without a delayed filter or truncation."""
    v=np.asarray(voice,dtype=np.float64)
    b=np.asarray(bed,dtype=np.float64)
    if v.ndim!=1 or v.shape!=b.shape or not len(v) or not np.isfinite(v).all() or not np.isfinite(b).all():
        raise ValueError("Invalid or mismatched audio stems")
    active=np.abs(v)>.012
    if not active.any():
        raise ValueError("Narration is silent")
    rms=np.sqrt(np.mean(v[active]**2))
    gain=min(3.,.13/max(rms,1e-9))
    speech=v*gain
    # Centered offline envelope, no filter group delay; duck around spoken samples.
    envelope=maximum_filter1d(np.abs(speech),size=max(1,int(.18*sr)))
    duck=uniform_filter1d(np.where(envelope>.018,.12,.35),size=max(1,int(.12*sr)))
    combined=speech+b*duck
    peak=max(1e-9,float(np.max(np.abs(combined))))
    scale=min(1.,.85/peak)
    return (combined*scale).astype(np.float32)

def physical_check(mixed, reference, sr):
    """Check overall shape AND the last active speech blocks; silence padding cannot pass."""
    m=np.asarray(mixed,dtype=np.float64)
    v=np.asarray(reference,dtype=np.float64)
    if m.shape!=v.shape or m.ndim!=1 or not np.isfinite(m).all() or not np.isfinite(v).all():
        return {"passed":False,"reason":"sample count/shape or finite check failed"}
    k=max(1,sr//50)
    n=len(v)//k*k
    if n<3*k:
        return {"passed":False,"reason":"speech window too short"}
    mr=np.sqrt(np.mean(m[:n].reshape(-1,k)**2,axis=1))
    vr=np.sqrt(np.mean(v[:n].reshape(-1,k)**2,axis=1))
    active=np.flatnonzero(vr>=max(.006,float(vr.max())*.10))
    if len(active)<3:
        return {"passed":False,"reason":"not enough active reference speech"}
    # Estimate gain robustly across the utterance, then compare tail activity.
    gain=float(np.median(mr[active]/vr[active]))
    tail=active[-min(len(active),max(3,round(.45*sr/k))):]
    ratio=mr[tail]/np.maximum(vr[tail]*gain,1e-9)
    # Waveform agreement in tail, not merely similar loudness from background music.
    mt=m[:n].reshape(-1,k)[tail].ravel()
    vt=v[:n].reshape(-1,k)[tail].ravel()
    denom=float(np.linalg.norm(mt)*np.linalg.norm(vt))
    tail_cos=float(np.dot(mt,vt)/denom) if denom>0 else 0.
    env=float(np.corrcoef(mr,vr)[0,1]) if np.std(mr)>1e-12 and np.std(vr)>1e-12 else 0.
    coverage=float(np.mean(ratio>=.40))
    passed=bool(np.isfinite(env) and env>=.65 and .10<=gain<=10 and coverage>=.90 and tail_cos>=.65)
    return {"passed":passed,"envelope_correlation":env if np.isfinite(env) else None,
            "tail_waveform_similarity":tail_cos,"tail_active_coverage":coverage,
            "reference_gain":gain,"tail_active_blocks":len(tail)}
