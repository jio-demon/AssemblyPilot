def call(name,args,n):
 r=rpc('tools/call',dict(name='lceda-pro.'+name,arguments=args),n)
 dump('mcp-'+name,r)
 return r['content'][0]['text']
print(call('help',{'path':'invoke'},3)[:900])
code="""
const tab=await eda.dmt_EditorControl.openDocument('PCB_UUID');
if(!tab||!await eda.dmt_EditorControl.waitForDocumentReady(tab))throw Error('document not ready');
const lines=await eda.pcb_PrimitiveLine.getAll('',1);
return lines.map(x=>[x.getState_PrimitiveId(),x.getState_StartX(),x.getState_StartY(),x.getState_EndX(),x.getState_EndY(),x.getState_LineWidth()]);
""".replace('PCB_UUID',read('create')['pcb'])
res=call('call',dict(path='invoke',input=dict(session=read('reopen')['sessionId'],code=code)),4)
print(res[:1000])
