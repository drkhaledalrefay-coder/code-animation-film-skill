"""Small resumable stage runner for the code-animation-film template."""
import argparse, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
from common import repo_root, find_blender, load_film_config, audio_dir
ROOT=repo_root(); BUILD=ROOT/'build'; STATE=BUILD/'state.json'; CFG=load_film_config()
def state():
    BUILD.mkdir(exist_ok=True); return json.loads(STATE.read_text()) if STATE.exists() else {}
def record(stage, **extra):
    s=state(); s[stage]={'done':True,'at':time.time(),**extra}; STATE.write_text(json.dumps(s,indent=2))
def run(cmd, **kw):
    print('RUN',' '.join(map(str,cmd))); return subprocess.run(list(map(str,cmd)),cwd=ROOT,check=True,**kw)
def blender(scene=True): return [find_blender(),'-b']+([str(BUILD/'film.blend')] if scene else ['--factory-startup'])
def probe():
    secs=CFG['total_frames']/CFG['fps']; hours=float(os.environ.get('BUDGET_HOURS','3'))
    BUILD.mkdir(exist_ok=True); log=BUILD/'logs'; log.mkdir(exist_ok=True)
    p=subprocess.run(blender(False)+['--python',ROOT/'scripts/probe_machine.py','--',str(secs),str(hours)],capture_output=True,text=True,check=True)
    (BUILD/'probe.json').write_text(p.stdout)
    block=re.search(r'PROBE_JSON_BEGIN\s*(.*?)\s*PROBE_JSON_END',p.stdout,re.S)
    if not block: raise RuntimeError('Probe did not emit its JSON marker block')
    data=json.loads(block.group(1)); plan=data['plan']; vram=data.get('vram_gb')
    plan.update({'budget_hours':hours,'film_seconds':secs,'res_percent':plan.get('res_pct',100),'spp':plan.get('spp',64)})
    projected=(data.get('est_s_per_frame_firstrain_scene') or 0)*CFG['total_frames']
    if data.get('gpu_backend')=='NONE' or projected>hours*7200:
        plan.update(engine='EEVEE',film_seconds=min(secs,max(5,hours*2)))
    elif projected>hours*3600:
        plan.update(engine='CYCLES',res_percent=75,spp=36)
    else:
        plan.update(engine='CYCLES',res_percent=100,spp=64)
    plan['subdivision_render_max']=2 if vram is not None and vram<=4 else None; plan['volumetrics']=not (vram is not None and vram<=4)
    (BUILD/'plan.json').write_text(json.dumps(plan,indent=2)); record('probe',plan=plan); print('PLAN',json.dumps(plan)); return plan
def require_approval(key):
    p=BUILD/'approvals.json'; a=json.loads(p.read_text()) if p.exists() else {}
    if not a.get(key): raise SystemExit(f"Approval required: run python scripts/run_film.py approve {key}")
def approve(key):
    p=BUILD/'approvals.json'; a=json.loads(p.read_text()) if p.exists() else {}; a[key]=True; p.write_text(json.dumps(a,indent=2)); print('APPROVED',key)
def storyboard():
    require_approval('storyboard'); record('storyboard'); print('STORYBOARD approved; idea-specific storyboard is supplied by the agent.')
def grey():
    require_approval('storyboard'); out=BUILD/'grey_frames'; out.mkdir(parents=True,exist_ok=True)
    run(blender()+['--python',ROOT/'scripts/render_grey.py','--',out,'1280',f"1-{CFG['total_frames']}"])
    run(['ffmpeg','-y','-framerate',str(CFG['fps']),'-i',out/'f%04d.png','-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-shortest','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac',BUILD/'grey_preview.mp4'])
    record('grey')
def audit():
    require_approval('grey')
    for script in ('audit.py','audit_eyeshell.py'):
        out=run(blender()+['--python',ROOT/'scripts'/script,'--','1'],capture_output=True,text=True).stdout
        (BUILD/(script+'.log')).write_text(out)
        summary=out.lower()
        if script=='audit.py':
            ok='audit summary bad frames: 0' in summary
        else: ok='audit eyeshell summary bad frames: 0' in summary
        if not ok: raise SystemExit(f'{script} did not confirm zero bad frames; inspect build/{script}.log')
    record('audit')
def calibrate():
    results={}; pct=json.loads((BUILD/'plan.json').read_text())['res_percent']; env=os.environ.copy(); env['RENDER_PCT']=str(pct)
    for i,sh in enumerate(CFG['shots'],1):
        p=run(blender()+['--python',ROOT/'scripts/probe.py','--',f"{sh['start']}-{sh['end']}"],capture_output=True,text=True,env=env)
        m=re.search(r'CALIB_JSON\s*(\{.*?\})',p.stdout,re.S)
        results[str(i)]=json.loads(m.group(1)) if m else [0,1]
    (BUILD/'calib.json').write_text(json.dumps(results,indent=2)); record('calibrate')
def stills():
    d=(BUILD/'stills').resolve(); d.mkdir(parents=True,exist_ok=True)
    for sh in CFG['shots']:
        f=(sh['start']+sh['end'])//2
        run(blender()+['--python',ROOT/'scripts/still.py','--',d,'64','50',str(f)])
    record('stills')
def render():
    p=json.loads((BUILD/'plan.json').read_text()); seconds=p['budget_hours']*3600
    env=os.environ.copy(); env['BLEND']=str(BUILD/'film.blend'); env['RENDER_PCT']=str(p['res_percent'])
    run([sys.executable,ROOT/'scripts/render_budget.py',BUILD/'frames',seconds,BUILD/'calib.json'],env=env); record('render')
def finish():
    run([sys.executable,ROOT/'scripts/finish.py',BUILD/'frames',BUILD/'finished']); audio=audio_dir()
    wav=next(iter(audio.glob('*mix.wav')),None) if audio.exists() else None
    if not wav and (ROOT/'audio').exists(): wav=next(iter((ROOT/'audio').glob('*mix.wav')),None)
    if not wav: raise SystemExit('Audio mix is missing; provide a mix WAV in AUDIO_SAMPLES_DIR or the project audio folder.')
    publish=ROOT/'publish'; publish.mkdir(exist_ok=True)
    grade=os.environ.get('GRADE','contrast=1.06:saturation=1.15:gamma=0.98')
    filt=f"[0:v]format=rgb48le,eq={grade},vignette=angle=PI/5:mode=forward,noise=alls=3:allf=t,format=yuv420p[v]"
    run(['ffmpeg','-y','-framerate',str(CFG['fps']),'-i',BUILD/'finished'/'f%04d.png','-i',wav,'-filter_complex',filt,'-map','[v]','-map','1:a','-c:v','libx264','-preset','slow','-crf','14','-tune','film','-profile:v','high','-pix_fmt','yuv420p','-c:a','aac','-b:a','320k','-ar','48000','-shortest','-movflags','+faststart',publish/'film.mp4']); record('finish')
def compare():
    src=ROOT/'publish'/'film.mp4'; out=ROOT/'publish'; out.mkdir(exist_ok=True)
    font=os.environ.get('FONT_FILE'); fontopt=f":fontfile='{font}'" if font else ''
    inputs=['-framerate',str(CFG['fps']),'-i',BUILD/'frames'/'f%04d.png','-framerate',str(CFG['fps']),'-i',BUILD/'finished'/'f%04d.png','-framerate',str(CFG['fps']),'-i',BUILD/'finished'/'f%04d.png','-i',src]
    def stack_filter(w,h,crop=False):
        fit=f'scale={w}:{int(w*608/1080) if crop else h},crop={w}:{h}' if crop else f'scale={w}:{h}'
        cells=[]
        for i,label in enumerate(('RAW','STABILIZED','GRADE','FINAL')):
            base=f'[{i}:v]'+('eq=contrast=1.06:saturation=1.15:gamma=0.98,' if i==2 else '')+fit
            cells.append(f"{base},drawtext=text='{label}'{fontopt}:x=18:y=18:fontsize=24:fontcolor=white:box=1:boxcolor=black@0.6[v{i}]")
        layout=f'xstack=inputs=4:layout=0_0|{w}_0|0_{h}|{w}_{h}' if not crop else 'vstack=inputs=4'
        cells.append(f"[v0][v1][v2][v3]{layout},drawtext=text='%{{pts\\:hms}}'{fontopt}:x=w-tw-20:y=h-th-20:fontsize=22:fontcolor=white[v]")
        return ';'.join(cells)
    for name,w,h,crop in [('compare_x.mp4',960,540,False),('compare_shorts.mp4',1080,480,True)]:
        filt=stack_filter(w,h,crop)
        run(['ffmpeg','-y',*inputs,'-filter_complex',filt,'-map','[v]','-an','-c:v','libx264','-pix_fmt','yuv420p',out/name])
    record('compare')
def publish():
    p=ROOT/'publish'; p.mkdir(exist_ok=True)
    (p/'PUBLISH.md').write_text('# Publish copy\n\n## Title options\n- A Small World, A New Beginning\n- After the First Rain\n- The Quiet Change\n\n## Description\nA wordless animated short about a small character meeting a changing world.\n\n## Tags\nanimation, Blender, 3D short, nature, short film\n\n## Pinned comment\nWhat moment stayed with you?\n\n## X post (English)\nA small change can make a whole world feel new. Watch the short.\n\n## X post (Arabic)\nتغيير صغير قد يجعل العالم كله يبدو جديدًا. شاهدوا الفيلم القصير.\n')
    record('publish')
def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('stage',nargs='?',default='all',choices=['all','probe','storyboard','grey','audit','calibrate','stills','render','finish','compare','publish','approve']); ap.add_argument('gate',nargs='?',choices=['storyboard','grey']); ap.add_argument('--dry-run',action='store_true'); a=ap.parse_args()
    if a.stage=='approve': approve(a.gate); return
    stages={'probe':probe,'storyboard':storyboard,'grey':grey,'audit':audit,'calibrate':calibrate,'stills':stills,'render':render,'finish':finish,'compare':compare,'publish':publish}
    sequence=list(stages) if a.stage=='all' else [a.stage]
    if a.dry_run: print('DRY RUN stages: '+' -> '.join(sequence)); return
    (BUILD/'logs').mkdir(parents=True,exist_ok=True)
    for name in sequence:
        with (BUILD/'logs'/f'{name}.log').open('a',encoding='utf8') as log:
            log.write(f"START {name} {time.ctime()}\n")
            stages[name](); log.write(f"DONE {name} {time.ctime()}\n")
if __name__=='__main__': main()
