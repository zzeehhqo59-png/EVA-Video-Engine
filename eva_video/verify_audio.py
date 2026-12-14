"""Fail closed on speech loss and likely script omissions; ASR is not human review."""
import json, os, re, subprocess, unicodedata
from pathlib import Path
import numpy as np
from audio_integrity import physical_check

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
        self.model=None
    def save(self):
        (self.output/'qa-report.json').write_text(json.dumps(self.report,ensure_ascii=False,indent=2),encoding='utf8')
    def check(self,a,expected,label):
        if self.model is None:
            from faster_whisper import WhisperModel
            self.model=WhisperModel('medium',device='cpu',compute_type='int8',cpu_threads=4)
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
        diagnostic=self.output/'diagnostics';diagnostic.mkdir(exist_ok=True)
        import soundfile as sf
        sf.write(diagnostic/'decoded-mp4.wav',a,self.sr,subtype='PCM_16')
        sf.write(diagnostic/'decoded-tail.wav',a[max(0,len(a)-6*self.sr):],self.sr,subtype='PCM_16')
        tail=vd-windows[-1][1]
        timing_ok=abs(vd-total)<=.08 and abs(ad-total)<=.08 and len(a)/self.sr>=windows[-1][1]+.9 and tail>=1.0
        self.report['timing']={'expected_duration':total,'video_duration':vd,'audio_duration':ad,'last_speech_end':windows[-1][1],'ending_hold':tail,'passed':bool(timing_ok)}
        all_ok=bool(timing_ok)
        for i,((start,end),expected) in enumerate(zip(windows,phrases)):
            l,r=round(start*self.sr),round(end*self.sr)
            mixed=a[l:r];ref=reference[l:r]
            physical=physical_check(mixed,ref,self.sr)
            result={'label':f'mux-audio-{i+1}','start':start,'end':end,**physical}
            self.report['checks'].append(result);self.save()
            print(json.dumps(result,ensure_ascii=False),flush=True)
            all_ok=physical['passed'] and all_ok
            # Give ASR real context before and after the utterance, never the answer.
            prev_end=windows[i-1][1] if i else 0.
            next_start=windows[i+1][0] if i+1<len(windows) else len(a)/self.sr
            left=max(0,round(max(prev_end,start-.10)*self.sr))
            right=min(len(a),round(min(next_start,end+.50)*self.sr))
            all_ok=self.check(a[left:right],expected,f'final-video-scene-{i+1}') and all_ok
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
