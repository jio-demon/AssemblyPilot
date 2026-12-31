"""Read-only LCEDA bridge. Capture input on an isolated working copy."""
from pathlib import Path
import hashlib, json, math, os, shutil, subprocess, tempfile, time

def digest(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()

def source_files(project):
    return {p.relative_to(project.parent).as_posix():digest(p)
            for p in sorted(project.parent.rglob('*')) if p.suffix in ('.epcb2','.esch2','.ecfg','.eprj3')}

def read_design(project, profile_reader=None):
    index=json.loads(project.read_text(encoding='utf-8-sig'))['profile']['pcbs']
    if len(index)!=1:raise ValueError('本版需单 PCB 工程，请先明确目标板')
    uid,meta=next(iter(index.items()))
    docs=list((project.parent/'pcb').glob('*.epcb2'))
    if len(docs)!=1:raise ValueError('无法唯一定位 PCB 源文件')
    records={};active=False
    for line in docs[0].read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():continue
        header,body=line.removesuffix('|').split('||',1)
        h=json.loads(header);k=h['type']
        if k=='DOCHEAD':
            b=json.loads(body)
            active=b['docType']=='PCB' and b['uuid']==uid
        elif active:
            key=k,h['id']
            if key in records and records[key][0]>=h['ticket']:continue
            records[key]=(h['ticket'],json.loads(body) if body else None)
    def of(kind):
        return [(i,b) for (k,i),(_,b) in records.items() if k==kind and b]
    if dict(of('META')).get('META',{}).get('board')!=meta['board']:raise ValueError('工程索引与 PCB 所属板不一致')
    names={b['parentId']:b['value'] for _,b in of('ATTR') if b['key']=='Designator'}
    components={}
    for i,b in of('COMPONENT'):
        ref=names.get(i)
        if ref in components or not ref:raise ValueError('位号缺失或重复')
        components[ref]=dict(xy=[b['x']*.0254,b['y']*.0254],layer=b['layerId'],angle=b['angle'],id=i)
    holes=[dict(id=i,xy=[b['centerX']*.0254,b['centerY']*.0254],diameter=b['hole']['width']*.0254)
           for i,b in of('PAD') if not b.get('plated') and (b.get('hole') or {}).get('holeType')=='ROUND']
    layer_mm={str(json.loads(i)[1]):b['thickness']*.0254 for i,b in of('LAYER_PHYS')}
    outline=[b['path'] for _,b in of('POLY') if b['layerId']==11]
    if len(outline)!=1:raise ValueError('需要唯一的闭合折线板框')
    path=outline[0]
    radius=0
    if path[:1]==['R']:
        if len(path)!=7 or not all(type(value) in (int,float) and math.isfinite(value) for value in path[1:]):
            raise ValueError('矩形板框参数无效')
        _,left,top,width,height,rotation,radius=path
        if rotation!=0 or min(width,height)<=0 or not 0<=radius<min(width,height)/2:
            raise ValueError('仅支持未旋转、圆角小于短边一半的矩形板框')
        right,bottom=left+width,top-height
        path=[left,top,right,top,right,bottom,left,bottom,left,top]
    if profile_reader:
        return dict(uuid=uid,name=meta['title'],components=components,holes=holes,layers_mm=layer_mm,
                    thickness=sum(layer_mm.values()), **profile_reader(path,radius*.0254))
    if any(type(value) not in (int,float) and value!='L' for value in path):raise ValueError('曲线板请从首页进入「异形装配」')
    coords=[v*.0254 for v in path if v!='L']
    if len(coords)!=10:raise ValueError('需要四边闭合的矩形板框')
    points=list(zip(coords[::2],coords[1::2]))
    xs,ys=zip(*points)
    if (points[0]!=points[-1] or len(set(xs))!=2 or len(set(ys))!=2 or len(set(points))!=4
            or any(left[0]!=right[0] and left[1]!=right[1] for left,right in zip(points,points[1:]))):
        raise ValueError('仅支持本版矩形板框')
    return dict(uuid=uid,name=meta['title'],source=source_files(project),components=components,
                holes=holes,layers_mm=layer_mm,thickness=sum(layer_mm.values()),outline=points,
                size=[max(xs)-min(xs),max(ys)-min(ys)],cornerRadius=radius*.0254)

def capture(project,out,exe):
    design=read_design(project)
    def cmd(*args):
        p=subprocess.run([str(exe),*args],capture_output=True,timeout=100,
                         creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        result=json.loads(p.stdout.decode('utf-8-sig'))
        if not result.get('ok'):raise RuntimeError(str(result.get('error'))[:600])
        return result['value']
    def busy():return any(t['status']!='closed' for t in cmd('session','list'))
    existing=cmd('doctor')['connected']
    if existing and busy():raise RuntimeError('已有 EDA 会话，未打开副本')
    if cmd('mode','query')['mode'] not in ('HALF_OFFLINE','OFFLINE'):raise RuntimeError('需要本地模式')
    with tempfile.TemporaryDirectory(prefix='panel-check-',ignore_cleanup_errors=True) as tmp:
        dest=Path(tmp)/project.parent.name
        shutil.copytree(project.parent,dest)
        session=cmd('open','--path',str(dest/project.name),'--headless','true')['sessionId']
        def invoke(code):return cmd('invoke','--session',session,'--timeout','60000','--code',code)
        try:
            for _ in range(25):
                time.sleep(.6)
                if design['uuid'] in invoke("return ((await eda.dmt_Board.getAllBoardsInfo())||[]).map(b=>b.pcb?.uuid);"):break
            else:raise RuntimeError('目标板未就绪')
            if not invoke("const id=await eda.dmt_EditorControl.openDocument("+json.dumps(design['uuid'])+");return !!id && await eda.dmt_EditorControl.waitForDocumentReady(id);"):
                raise RuntimeError('文档未就绪')
            v=invoke("""await eda.pcb_PrimitivePour.rebuildAllCopperRegions();
              const parts=await eda.pcb_PrimitiveComponent.getAll();
              const pads=await eda.pcb_PrimitivePad.getAll();
              return {parts:parts.map(p=>[p.getState_Designator(),p.getState_X(),p.getState_Y(),p.getState_Layer(),p.getState_Rotation()]),
              pads:pads.filter(p=>!p.getState_Metallization()).map(p=>[p.getState_X(),p.getState_Y(),p.getState_Hole()]),
              nets:await eda.pcb_Net.getAllNetsName(),drc:await eda.pcb_Drc.check(true,false,false),details:await eda.pcb_Drc.checkDetailed()};""")
            target=Path(tmp)/'assemblypilot-export.step'
            result=invoke("const f=await eda.pcb_ManufactureData.get3DFile("+json.dumps(design['name'])+
                          ",'step',['Component Model'],'Outfit',false);"
                          "if(f.size<4000000)return await f.text();"
                          "return await eda.sys_FileSystem.saveFileToFileSystem("+json.dumps(target.as_posix())+",f) ? f.size : 0;")
            if isinstance(result,str):
                content=result.encode('utf8')
            elif result and target.is_file() and target.stat().st_size==result:
                content=target.read_bytes()
            else:raise RuntimeError('客户端无法写入临时 STEP 或文件长度不符')
            if not content.rstrip().endswith(b'END-ISO-10303-21;'):raise RuntimeError('STEP 文件不完整')
        finally:
            cmd('session','close','--session',session,'--destroy')
            if not existing and not busy():cmd('stop')
    if source_files(project)!=design['source']:raise RuntimeError('提取期间工程发生变化，请重新读取')
    out.mkdir(parents=True,exist_ok=True)
    native=out/'eda.step'
    native.write_bytes(content)
    v.update(uuid=design['uuid'],source=design['source'],step_hash=digest(native))
    (out/'capture.json').write_text(json.dumps(v,indent=2,ensure_ascii=False),encoding='utf8')
    print('CLI',len(v['parts']),'parts;',len(v['pads']),'holes;',len(content),'STEP bytes; DRC',v['drc'])

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    capture(root/'stage0/PanelR03/PanelR03.eprj3',root/'reports',
            os.environ.get('LCEDA_EXE',root.parent/'预研/cli-test/app/lceda-pro.exe'))
