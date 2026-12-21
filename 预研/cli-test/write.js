const key='33b704a990cff8db';
const tab=await eda.dmt_EditorControl.openDocument(key);
if(!tab||!await eda.dmt_EditorControl.waitForDocumentReady(tab))throw Error('document not ready');
const existing=await eda.pcb_PrimitiveLine.getAll();
if(existing.length!==0) throw Error('expected empty PCB');
const line=await eda.pcb_PrimitiveLine.create('',1,2000,2000,2600,2000,10,false);
return {saved:await eda.pcb_Document.save(),id:line.getState_PrimitiveId()};
