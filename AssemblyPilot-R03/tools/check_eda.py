import json,subprocess,sys,pathlib,os,time
from board import ROOT,OUT
exe=pathlib.Path(os.environ.get('LCEDA_EXE',ROOT.parent/'预研/cli-test/app/lceda-pro.exe'))
def call(*args,timeout=100):
 p=subprocess.run([exe,*args],capture_output=True,timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW)
 s=p.stdout.decode('utf-8-sig').strip()
 try:r=json.loads(s)
 except:raise ValueError((p.returncode,s[:300],p.stderr[:100]))
 if not r.get('ok'):raise ValueError(str(r)[:1000])
 return r['value']
def dump(name,v):
 (ROOT/'checks'/(name+'.json')).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':
 for f in (OUT/'PanelR03').rglob('*.*'):
    if f.suffix not in ['.epcb2','.esch2','.ecfg']:continue
    v=call('format','validate','--file',str(f))
    print(f.name,v['summary']);dump(f.name,v)
    seen=set()
    for t in v['problems']:
        if t['severity']=='info':continue
        key=t.get('type'),t.get('field'),t.get('code')
        if key not in seen: print(key,t['message'][:145]);seen.add(key)
    if not v['ok']:sys.exit(1)
