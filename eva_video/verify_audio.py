"""Fail closed on speech loss and likely script omissions; ASR is not human review."""
import json, os, re, subprocess, unicodedata
from pathlib import Path
import numpy as np
from faster_whisper import WhisperModel

def norm(text):
    text=unicodedata.normalize('NFC',text)
    # Common ASR spelling for repeated Thai words.
    text=re.sub(r'ใหม่\s*ๆ','ใหม่ ใหม่',text)
    text=re.sub(r'ใหม่\s*ใหม่','ใหม่ใหม่',text)
    return ''.join(c for c in text if '\u0e01'<=c<='\u0e4e' or c.isalnum())

def edit(a,b):
    prev=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        row=[i]
        for j,y in enumerate(b,1):
            row.append(min(row[-1]+1,prev[j]+1,prev[j-1]+(x!=y)))
        prev=row
    return prev[-1]

class VoiceQA:
    def __init__(self,output,sr):
        self.output=Path(output);self.sr=sr
        self.report={'status':'in_progress','model':'faster-whisper medium (multilingual)','checks':[],'limitations':'ASR is an estimate, not a guarantee of exact pronunciation or completeness.'}
        self.save()
        self.model=WhisperModel('medium',device='cpu',compute_type='int8',cpu_threads=4)
    def save(self):
        (self.output/'qa-report.json').write_text(json.dumps(self.report,ensure_ascii=False,indent=2),encoding='utf8')
    def check(self,a,expected,label):
        from scipy.signal import resample_poly
        x=resample_poly(np.asarray(a,dtype=np.float32),2,3) if self.sr==24000 else a
        segments,_=self.model.transcribe(x,language='th',beam_size=5,temperature=0,condition_on_previous_text=False,vad_filter=False,word_timestamps=True)
        actual=' '.join(s.text for s in segments)
        e,b=norm(expected),norm(actual)
        cer=edit(e,b)/max(1,len(e))
        # Exact lexical endings are important; ASR can still misrecognize them.
        tail_ok=True
        if 'ความรู้ใหม่ใหม่' in e:
            tail_ok='ความรู้ใหม่ใหม่' in b
        ok=bool(b) and cer<=.30 and len(b)>=.75*len(e) and len(b)<=1.30*len(e) and tail_ok
        result={'label':label,'expected':expected,'recognized':actual,'character_error_rate':round(cer,4),'ending_ok':tail_ok,'passed':ok}
        self.report['checks'].append(result);self.save()
        print(json.dumps(result,ensure_ascii=False),flush=True)
        return ok
    def fail(self,reason):
        self.report['status']='failed'
        self.report['failure_reason']=str(reason)
        self.save()
    def verify_video(self,path,info,total,windows,phrases,reference):
        streams={s['codec_type']:s for s in info['streams']}
        vd=float(streams['video']['duration']);ad=float(streams['audio']['duration'])
        a=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:a:0','-ac','1','-ar',str(self.sr),'-f','f32le','-']),dtype='<f4')
        tail=vd-windows[-1][1]
        timing_ok=abs(vd-total)<=.08 and abs(ad-total)<=.08 and len(a)/self.sr>=windows[-1][1]+.9 and tail>=1.0
        self.report['timing']={'expected_duration':total,'video_duration':vd,'audio_duration':ad,'last_speech_end':windows[-1][1],'ending_hold':tail,'passed':bool(timing_ok)}
        all_ok=bool(timing_ok)
        for i,((start,end),expected) in enumerate(zip(windows,phrases)):
            l,r=round(start*self.sr),round(end*self.sr)
            mixed=a[l:r];ref=reference[l:r]
            corr=float(np.corrcoef(mixed,ref)[0,1]) if len(mixed)==len(ref) and len(ref)>1 else 0.
            # AAC/filter latency can lower sample correlation; compare 20 ms RMS envelopes instead.
            k=self.sr//50; n=min(len(mixed),len(ref))//k*k
            if n>=2*k:
                m=np.sqrt(np.mean(mixed[:n].reshape(-1,k)**2,axis=1))
                v=np.sqrt(np.mean(ref[:n].reshape(-1,k)**2,axis=1))
                env=float(np.corrcoef(m,v)[0,1])
            else:env=0.
            physical=bool(np.isfinite(env) and env>=.65)
            self.report['checks'].append({'label':f'mux-audio-{i+1}','start':start,'end':end,'wave_correlation':corr if np.isfinite(corr) else None,'envelope_correlation':env if np.isfinite(env) else None,'passed':physical})
            all_ok=physical and all_ok
            all_ok=self.check(mixed,expected,f'final-video-scene-{i+1}') and all_ok
        self.report['status']='passed' if all_ok else 'failed';self.save()
        summary=Path(os.environ['GITHUB_STEP_SUMMARY']) if os.environ.get('GITHUB_STEP_SUMMARY') else None
        if summary:
            with summary.open('a',encoding='utf8') as f:
                f.write(f"## Narration QA: {self.report['status'].upper()}\n\nVideo {vd:.2f}s / audio {ad:.2f}s / tail hold {tail:.2f}s\n\n")
                for c in self.report['checks']:
                    f.write(f"- {'PASS' if c['passed'] else 'FAIL'} {c['label']}: {c.get('recognized','')}\n")
        if not all_ok:
            path.unlink(missing_ok=True)
            raise RuntimeError('Final video failed narration QA; no approved MP4 exported')
