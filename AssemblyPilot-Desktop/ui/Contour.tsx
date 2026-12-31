import React,{useEffect,useRef,useState} from 'react'
import * as THREE from 'three'
import {OrbitControls} from 'three/addons/controls/OrbitControls.js'
import {ArrowLeft, Box, CheckCircle2, Download, FolderOpen, Layers, RotateCw, Save, ScanLine} from 'lucide-react'
import './contour.css'

const bridge=(window as any).chrome?.webview
const roles:Record<string,string>={base:'底壳',lid:'上盖',shield:'护板',key:'键帽',detail:'配件'}
const palette:Record<string,string>={board:'#118471',base:'#20526a',lid:'#178d94',shield:'#a5dfca',key:'#fff1c7',detail:'#93e2ca',component:'#283f50'}
const views=['整机','正面','背面','分解','开盖','板组','底仓','定位']
const lifts:Record<string,number>={base:-16,shield:2,component:9,board:9,key:28,lid:23,detail:23}
const tint=(label:string,role:string)=>label.startsWith('K1-')?'#ffbd38':/^K[78]-/.test(label)?'#ff7352':
  label==='E-Eye'?'#142e43':label.startsWith('SW')?'#d8dfe0':label.startsWith('BT')?'#e6ae56':
  label.startsWith('LS')?'#526c89':label.startsWith('S1-')?'#fe754f':label==='D1'?'#ff5444':palette[role]

function Scene({meshes,view,hit,selected,pick}:any){
  const host=useRef<HTMLDivElement>(null)
  const [failed,setFailed]=useState(false)
  useEffect(()=>{
    const node=host.current!
    const scene=new THREE.Scene()
    let renderer:THREE.WebGLRenderer
    try{renderer=new THREE.WebGLRenderer({alpha:true,antialias:true})}catch{setFailed(true);return}
    renderer.setPixelRatio(Math.min(1.6,devicePixelRatio))
    node.appendChild(renderer.domElement)
    const camera=new THREE.OrthographicCamera(-1,1,1,-1,.1,5000)
    camera.up.set(0,0,1)
    const controls=new OrbitControls(camera,renderer.domElement)
    controls.enableDamping=false
    const group=new THREE.Group()
    scene.add(group,new THREE.HemisphereLight(0xffffff,0xe3edf7,1.85))
    const light=new THREE.DirectionalLight(0xfff8ee,2.25)
    light.position.set(-20,-45,90)
    const back=new THREE.DirectionalLight(0xe8faff,1.2)
    back.position.set(50,20,-75)
    scene.add(light,back)
    const bytes=(text:string)=>Uint8Array.from(atob(text),value=>value.charCodeAt(0)).buffer
    for(const item of meshes){
      const {label,role}=item
      if(view==='板组'&&!['board','component'].includes(role))continue
      if(view==='开盖'&&['lid','key','detail'].includes(role))continue
      if(view==='底仓'&&!['base','shield'].includes(role))continue
      if(view==='定位'&&hit&&!hit.pair.includes(label))continue
      const geo=new THREE.BufferGeometry()
      geo.setAttribute('position',new THREE.BufferAttribute(new Float32Array(bytes(item.positions)),3))
      geo.setIndex(new THREE.BufferAttribute(new Uint32Array(bytes(item.triangles)),1))
      geo.computeVertexNormals()
      const material=new THREE.MeshStandardMaterial({color:tint(label,role),roughness:.72,side:THREE.DoubleSide})
      if(view==='定位'&&role==='shield'){material.transparent=true;material.opacity=.64}
      if(selected===label)material.emissive.setHex(0x244532)
      const mesh=new THREE.Mesh(geo,material)
      mesh.name=label
      if(view==='分解')mesh.position.z=lifts[role]||0
      const lines=new THREE.LineSegments(new THREE.EdgesGeometry(geo,32),new THREE.LineBasicMaterial({
        color:selected===label?0xf89125:0x0d3442,transparent:true,opacity:selected===label?.95:.35}))
      mesh.add(lines)
      group.add(mesh)
    }
    if(!group.children.length){controls.dispose();renderer.dispose();node.removeChild(renderer.domElement);return}
    const bounds=new THREE.Box3().setFromObject(group)
    const center=bounds.getCenter(new THREE.Vector3())
    const size=bounds.getSize(new THREE.Vector3())
    if(view==='定位'&&hit)for(const point of hit.points){
      const marker=new THREE.Mesh(new THREE.RingGeometry(3.9,4.55,48),
        new THREE.MeshBasicMaterial({color:0xff4525,depthTest:false,transparent:true,side:THREE.DoubleSide}))
      marker.position.set(...point as [number,number,number])
      marker.renderOrder=10
      scene.add(marker)
    }
    const direction=view==='背面'?[0,-.001,-1]:['正面','定位','板组'].includes(view)?[0,-.001,1]:
      view==='分解'?[.42,-1,.64]:[-.32,-.73,1.32]
    controls.target.copy(center)
    camera.position.copy(center).addScaledVector(new THREE.Vector3(...direction).normalize(),Math.max(220,size.length()*2))
    controls.update()
    const draw=()=>renderer.render(scene,camera)
    const resize=()=>{
      const width=node.clientWidth,height=node.clientHeight
      if(!width||!height)return
      const ratio=width/height
      const half=Math.max((size.x+size.y*.35)/ratio,size.y+size.z*.78)*.59
      Object.assign(camera,{left:-half*ratio,right:half*ratio,top:half,bottom:-half})
      camera.updateProjectionMatrix()
      renderer.setSize(width,height)
      draw()
    }
    const observer=new ResizeObserver(resize)
    observer.observe(node)
    controls.addEventListener('change',draw)
    const ray=new THREE.Raycaster()
    const select=(event:MouseEvent)=>{
      ray.setFromCamera(new THREE.Vector2(2*event.offsetX/node.clientWidth-1,1-2*event.offsetY/node.clientHeight),camera)
      const first=ray.intersectObjects(group.children,false)[0]
      if(first)pick(first.object.name)
    }
    renderer.domElement.addEventListener('dblclick',select)
    resize()
    return ()=>{
      observer.disconnect()
      controls.dispose()
      scene.traverse((object:any)=>{object.geometry?.dispose();object.material?.dispose()})
      renderer.dispose()
      node.removeChild(renderer.domElement)
    }
  },[meshes,view,hit,selected])
  return <div className="cvCanvas" ref={host}>{failed&&'WebGL 2 不可用，请检查图形环境'}</div>
}

export default function Contour({close}:{close:()=>void}){
  const [data,setData]=useState<any>()
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [saved,setSaved]=useState('')
  const [view,setView]=useState('整机')
  const [tab,setTab]=useState(0)
  const [selected,setSelected]=useState('')
  const [params,setParams]=useState<any>({})
  const [part,setPart]=useState<any>()
  const [hitIndex,setHit]=useState(0)
  const [unsaved,setUnsaved]=useState(false)
  const operation=useRef('')
  const call=(action:string,extra:any={})=>{
    if(busy)return
    operation.current=action
    setBusy(true);setError('');setSaved('')
    bridge.postMessage({action,...extra})
  }
  useEffect(()=>{
    const listen=({data:event}:any)=>{
      if(event.kind==='curveState'){
        setData(event);setParams(event.params);setPart(null);setSelected('');setHit(0)
        setUnsaved(operation.current!=='curveOpen')
        setView('整机')
        setTab(event.mode==='custom'?2:event.mode==='auto'?1:0)
      }
      if(event.kind==='curveReport'){
        setData((current:any)=>({...current,report:event.report}))
        setHit(0)
        if(event.report.hits.length)setView('定位')
      }
      if(event.kind==='curveSaved'){
        setSaved(event.name)
        if(operation.current==='curveSave')setUnsaved(false)
      }
      if(['curveError','offline','error'].includes(event.kind)){setError(event.text);setBusy(false)}
      if(event.kind==='curveDone')setBusy(false)
    }
    bridge.addEventListener('message',listen)
    return ()=>bridge.removeEventListener('message',listen)
  },[])
  const edit=part&&JSON.stringify(part)!==JSON.stringify(data.parts[selected])
  const dirty=edit||data&&JSON.stringify(params)!==JSON.stringify(data.params)
  const report=dirty?null:data?.report
  const hit=report?.hits[hitIndex]
  const mode=data?.mode
  const choose=(key:string)=>{
    if(dirty)return
    if(mode==='custom'&&data.parts[key]){
      setSelected(key);setPart(data.parts[key]);setTab(2)
    }
  }
  const confirmLoss=()=>!(dirty||unsaved)||confirm('有未另存的修改，确认放弃？')
  const field=(key:string,name:string)=><label key={key}>{name}<input id={'cv-'+key} type="number" step="0.1"
    value={params[key]} onChange={event=>setParams({...params,[key]:event.target.value===''?'':+event.target.value})}/></label>
  const options=(key:string,values:any[],name:string)=><label>{name}<select id={'cv-'+key} value={params[key]}
    onChange={event=>setParams({...params,[key]:key==='screw'?+event.target.value:event.target.value})}>
    {values.map(value=><option key={value} value={value}>{key==='screw'?'M':''}{value}</option>)}</select></label>
  const check=(key:string,title:string)=><label className="cvCheck"><input type="checkbox" id={'cv-'+key} checked={params[key]}
    onChange={event=>setParams({...params,[key]:event.target.checked})}/>{title}</label>
  return <div className="cv" data-mode={mode||'empty'} data-busy={busy?'yes':'no'}>
    <div className="cvTop row"><button disabled={busy} onClick={()=>confirmLoss()&&close()}><ArrowLeft/>首页</button>
      <strong>AssemblyPilot <em>/</em> 异形装配</strong><span className="cvTag">0.7 PREVIEW</span><span className="spacer"/>
      <button disabled={busy} id="cvOpen" onClick={()=>confirmLoss()&&call('curveOpen')}><FolderOpen/>打开工程</button>
      <button id="cvSave" disabled={!data||dirty||busy} onClick={()=>call('curveSave')}><Save/>另存工程</button>
      <button id="cvExport" className="primary" disabled={!report||!!hit||busy} onClick={()=>call('curveExport')}><Download/>导出评审包</button>
    </div>
    {!data?<div className="cvWelcome"><div className="cvTag">ASSEMBLYPILOT　 /　 CONTOUR</div>
      <h1>从板框到整机</h1><p>读取单板闭合轮廓，生成基础壳，或接入同基准的定制分件。</p>
      <button disabled={busy} className="primary" id="cvStart" onClick={()=>call('curveOpen')}><FolderOpen/>打开 .eprj3 或 .apilot</button></div>:
      <div className="cvLayout">
        <section className="cvModel">
          <div className="cvInfo"><div><strong>{data.title}</strong>　{data.size.join(' × ')} × {data.thickness} mm</div>
            <span>{data.arcs} 段圆弧　/　{data.holes.length} 安装孔　/　{data.keys} 按键</span></div>
          <Scene meshes={data.meshes} view={view} selected={selected} hit={hit} pick={choose}/>
          <div className="cvViews">{views.map((item,index)=>index===7&&!hit?null:
            <button key={item} id={'view'+index} className={item===view?'on':''} onClick={()=>setView(item)}>{item}</button>)}</div>
          <div className="cvLegend"><span>{mode==='board'?'板组':mode==='auto'?'自动基础壳':'定制装配'} · {data.meshes.length} 组</span>
            <span>拖动旋转 · 滚轮缩放 · 双击选件</span></div>
        </section>
        <div className="cvRail">
          <div className="cvTabs">{['板组','基础壳','定制壳'].map((title,index)=>
            <button id={'tab'+index} disabled={dirty||busy} key={title} className={tab===index?'on':''}
              onClick={()=>{setTab(index);setError('');setSaved('')}}>0{index+1}　{title}</button>)}</div>
          <fieldset className="cvControls" disabled={busy}>
          {tab===0?<><h2><Box/> 板框与器件</h2>
            <p>毫米 · 板底 Z = 0，正面朝 +Z。轮廓取自 EDA，安装孔按圆形 NPTH 读取。</p>
            <div className="cvList">{data.holes.map((diameter:number,index:number)=><div key={index}>H{index+1} <b>Ø {diameter}</b></div>)}</div>
            <button className="full" id="cvDevices" onClick={()=>call('curveDevices')}><Layers/>{data.components?'更换':'载入'}器件组 STEP</button>
            <p>同基准、不含 PCB。{data.components?`已载入 ${data.components} 组，按输入实体检查。`:'尚未载入，无法检查器件。'}</p>
            <button className="full primary" id="cvNext" onClick={()=>setTab(1)}>配置基础壳 →</button></>:
          tab===1?<><h2><Layers/> 沿轮廓生成</h2>
            <div className="cvFields">{field('wall','壁厚')}{field('gap','侧隙')}{options('screw',[2,2.5],'螺钉')}
              {field('floorGap','底余量')}{field('top','盖内 Z')}{field('key','键孔 Ø')}</div>
            <p>按背面最低点留底，SW 顶层开孔。确认接口位置与实际行程后再勾选。</p>
            {check('usb','U1 · USB-C 侧壁开口')}
            {params.usb&&<div className="cvFields">{options('axis',['+Y','-Y','+X','-X'],'外侧')}{field('center','横向中心')}{field('level','中心 Z')}{field('width','宽')}{field('height','高')}</div>}
            {check('slot','S1 · 顶面拨动槽')}
            {params.slot&&<div className="cvFields">{field('sx','中心 X')}{field('sy','中心 Y')}{options('direction',['X','Y'],'轴向')}
              {field('length','柄含余量')}{field('travel','全行程')}{field('breadth','槽宽')}</div>}
            <button className="primary full" id="cvBuild" onClick={()=>call('curveMode',{mode:'auto',params})}>生成并启用基础壳</button>
            {mode==='auto'&&!dirty&&<p>下腔深 {data.depth} mm · 含 {data.holes.length} 根安装柱</p>}
            {dirty&&<button onClick={()=>setParams(data.params)}>撤销输入</button>}</>:
          <><h2><Layers/> 定制分件</h2>
            <p>同坐标 STEP，每件一个实体。整套导入会替换原套件，停用自动壳与开孔。</p>
            <button className="full" id="cvParts" disabled={dirty} onClick={()=>call('curveParts')}>导入整套 STEP</button>
            {mode!=='custom'&&Object.keys(data.parts).length>0&&<button id="cvCustom" className="full primary" onClick={()=>call('curveMode',{mode:'custom'})}>切回定制壳</button>}
            {mode==='custom'&&<><div className="cvParts">{Object.keys(data.parts).sort().map(key=>
              <button key={key} disabled={dirty} id={'part-'+key} className={key===selected?'on':''} onClick={()=>choose(key)}>
                <i style={{background:tint(key,data.parts[key].role)}}/>{key}</button>)}</div>
              {part&&<><div className="row"><b>{selected}</b><span className="spacer"/><select value={part.role}
                onChange={event=>setPart({...part,role:event.target.value})}>{Object.keys(roles).map(key=><option value={key} key={key}>{roles[key]}</option>)}</select></div>
                <div className="cvFields">{part.xyz.map((value:number,index:number)=><label key={index}>Δ {'XYZ'[index]}
                  <input id={'shift'+index} type="number" step=".1" value={value} onChange={event=>{
                    const xyz=part.xyz.slice();xyz[index]=event.target.value===''?'':+event.target.value;setPart({...part,xyz})
                  }}/></label>)}</div>
                {edit?<div className="row"><button id="cvApply" onClick={()=>call('curveEdit',{key:selected,...part})}>应用修改</button>
                  <button onClick={()=>setPart(data.parts[selected])}>取消</button></div>:
                  <button className="full" id="cvReplace" onClick={()=>call('curveReplace',{key:selected})}>替换此件 STEP</button>}</>}
            </>}</>}
          </fieldset>
          <div className={'cvAudit '+(hit?'warn':report?'pass':'')}>
            <div className="row"><strong>{hit?`发现 ${report.hits.length} 对干涉`:report?'未检出超限重叠':dirty?'修改尚未应用':'待静态复验'}</strong>
              <span className="spacer"/><button disabled={mode==='board'||busy||dirty} id="cvVerify" onClick={()=>call('curveVerify')}><ScanLine/>实体复验</button></div>
            {report&&<p>{report.count} 组 · {report.checks} 次实体求交 · 阈值 0.0001 mm³</p>}
            {report?.hits.map((item:any,index:number)=><button key={index} onClick={()=>{setHit(index);setView('定位')}}>{item.pair.join(' × ')}　{item.volume} mm³</button>)}
          </div>
        </div>
      </div>}
    <div className={'cvStatus row '+(error?'warn':'')}>{busy?<><RotateCw/>正在处理，请稍候…</>:error|| (saved?<><CheckCircle2/>已保存 · {saved}</>:
      '本地工作台　 /　 仅检查静态实体，不代替公差、走线和实物试装。')}</div>
  </div>
}
