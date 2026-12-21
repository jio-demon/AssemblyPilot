import json,subprocess,pathlib,sys
def dump(f,o):pathlib.Path(f+'.json').write_text(json.dumps(o,ensure_ascii=False,indent=2),'utf8')
def read(f):return json.loads(pathlib.Path(f+'.json').read_text('utf-8-sig'))['value']
p=subprocess.Popen([r'app\lceda-pro.exe','--mcp','stdio'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=open('mcp-stderr.log','w'),creationflags=subprocess.CREATE_NO_WINDOW)
def rpc(method,params,n=None):
 o=dict(jsonrpc='2.0',method=method,params=params)
 if n:o['id']=n
 p.stdin.write((json.dumps(o)+'\n').encode());p.stdin.flush()
 if n:
  for line in p.stdout:
   if not line.strip():continue
   r=json.loads(line)
   if r.get('id')==n:
    if 'error' in r:raise Exception(r)
    return r['result']
  raise Exception('Disconnected')
try:
 init=rpc('initialize',dict(protocolVersion='2025-06-18',capabilities={},clientInfo=dict(name='local-cli-check',version='1')),1)
 print(init,flush=True);dump('mcp-init',init)
 rpc('notifications/initialized',{})
 items=rpc('tools/list',{},2)['tools'];dump('tools',items)
 print([x['name'] for x in items])
 for t in items:
  if 'invoke' in t['name']:print(str(t)[:1600])
 if len(sys.argv)>1:exec(pathlib.Path('call.py').read_text('utf8'))
finally:
 p.stdin.close()
 try:p.wait(3)
 except subprocess.TimeoutExpired:p.terminate();p.wait()

