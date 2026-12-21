from check_eda import *
import tempfile,shutil
existing=call('doctor')['connected']
if existing and any(row['status']!='closed' for row in call('session','list')):raise Exception('Existing EDA session; use a dedicated check later')
tmp=pathlib.Path(tempfile.mkdtemp(prefix='ap-read-'))/'PanelR02'
shutil.copytree(OUT/'PanelR02',tmp)
pr=tmp/'PanelR02.eprj3'
ids=json.loads(pr.read_text())['profile']
s=call('open','--path',str(pr),'--headless','true')['sessionId']
def invoke(txt):
    return call('invoke','--session',s,'--timeout','60000','--code',txt)
try:
    time.sleep(2)
    for i in range(22):
        boards=invoke('return ((await eda.dmt_Board.getAllBoardsInfo())||[]).map(o=>o.name);')
        if boards:break
        time.sleep(.45)
    print('boards',boards,flush=True)
    for kind in ['sheets','pcbs']:
        id=next(iter(ids[kind]))
        res=invoke(f"""const t=await eda.dmt_EditorControl.openDocument('{id}');
        if(!t||!await eda.dmt_EditorControl.waitForDocumentReady(t)) throw Error('open failed');return true;""")
        time.sleep(1)
        if kind=='sheets':
            dump('sch-net',invoke("await eda.sch_Document.waitForAllDocsConsistent();return await (await eda.sch_ManufactureData.getNetlistFile('Panel','Protel2')).text();"))
        else:
            print('rebuilt',invoke("await eda.pcb_PrimitivePour.rebuildAllCopperRegions();return (await eda.pcb_PrimitivePoured.getAll()).length;"))
            dump('pcb-net',invoke("return await eda.pcb_Net.getNetlist();"))
            if '--step' in sys.argv:
                (OUT/'STEP').mkdir(exist_ok=True)
                step=invoke("const f=await eda.pcb_ManufactureData.get3DFile('Panel','step',['Component Model'],'Outfit',false);return await f.text();")
                assert step.startswith('ISO-10303') and step.strip().endswith('END-ISO-10303-21;')
                (OUT/'STEP/00_eda_board.step').write_text(step,encoding='utf8',newline='')
                print('step bytes',len(step))
        js="""const c=await eda.pcb_PrimitiveComponent.getAll();
        const pass=await eda.pcb_Drc.check(true,false,false);
        return {components:c.map(o=>o.getState_Designator()),trackCount:(await eda.pcb_PrimitiveLine.getAll()).length,viaCount:(await eda.pcb_PrimitiveVia.getAll()).length,pours:(await eda.pcb_PrimitivePour.getAll()).length,poured:(await eda.pcb_PrimitivePoured.getAll()).length,pass,details:pass?[]:await eda.pcb_Drc.checkDetailed()};""" if kind=='pcbs' else """
        await eda.sch_Document.waitForAllDocsConsistent();
        return {count:(await eda.sch_PrimitiveComponent.getAll()).length,drc:await eda.sch_Drc.check(true,false,true)};"""
        data=invoke(js);dump('client-'+kind,data);print(kind,str(data)[:700],flush=True)
        if kind=='pcbs' and data['pass'] and '--gerber' in sys.argv:
            import base64,zipfile
            payload=invoke("""const f=await eda.pcb_ManufactureData.getGerberFile('PanelR02');
                const bytes=new Uint8Array(await f.arrayBuffer());let raw='';
                for(let pos=0;pos<bytes.length;pos+=8192) raw+=String.fromCharCode(...bytes.subarray(pos,pos+8192));
                return btoa(raw);""")
            file=ROOT/'checks'/'PanelR02-CAM-review.zip'
            file.write_bytes(base64.b64decode(payload,validate=True))
            with zipfile.ZipFile(file) as archive:
                assert archive.testzip() is None
                print('CAM',archive.namelist())
finally:
    print(call('session','close','--session',s,'--destroy'))
    time.sleep(1)
    if not existing and not any(row['status']!='closed' for row in call('session','list')):print(call('stop'))
