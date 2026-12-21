if(!await eda.dmt_Project.waitForReady('2ef7fa08a1835ead60fb87f62c0b6c39e32c7e8870264c69182c9655a8f4cec3'))throw Error('project not ready');
const tab=await eda.dmt_EditorControl.openDocument('33b704a990cff8db');
if(!tab||!await eda.dmt_EditorControl.waitForDocumentReady(tab))throw Error('document not ready');
const lines=await eda.pcb_PrimitiveLine.getAll('',1);
if(lines.length!==1||lines[0].getState_PrimitiveId()!=='5897906b0a5bcf90')throw Error('identity mismatch');
const layer=EPCB_LayerId.BOARD_OUTLINE;
if(!(await eda.pcb_PrimitivePolyline.getAll()).filter(p=>p.getState_Layer()===layer).length){
const poly=eda.pcb_MathPolygon.createPolygon([1800,1800,'L',2800,1800,2800,2300,1800,2300,1800,1800]);
const outline=await eda.pcb_PrimitivePolyline.create('',11,poly,5,false);
}
const count=(await eda.pcb_PrimitivePolyline.getAll()).filter(p=>p.getState_Layer()===layer).length;
if(count!==1||!await eda.pcb_Document.save())throw Error('board outline not saved '+count);
const f=await eda.pcb_ManufactureData.get3DFile('CliProbe','step',['Component Model'],'Outfit',true);
if(!f)return {count,step:false};
const src=await f.text();
return {count,name:f.name,bytes:f.size,header:src.startsWith('ISO-10303-21'),footer:src.trim().endsWith('END-ISO-10303-21;'),solid:/MANIFOLD_SOLID_BREP|BREP_WITH_VOIDS|FACETED_BREP/.test(src),text:src.length<500000?src:undefined};



