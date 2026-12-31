import React, {useEffect, useRef, useState} from 'react'
import {createRoot} from 'react-dom/client'
import {Layers3, FolderOpen, ChevronRight, ChevronDown, Plus, FileBox, CircleCheck, TriangleAlert,
  X, Download, Eye, EyeOff, ScanLine, RefreshCw, PanelLeft, Expand, Minimize2,
  ArrowRight, Box, History, ClipboardList, SlidersHorizontal, Cpu, Monitor, Wrench,
  CircleDot, FileSpreadsheet, Info, Crosshair, ArrowLeft, Cable, Folder, ShieldCheck, Unplug, CirclePlay} from 'lucide-react'
import Viewer, {Parts} from './Viewer'
import {Design, Manufacturing} from './Engineering'
import './style.css'
import Pilot,{ServiceForm} from './Pilot'
import SkillCenter from './SkillCenter'
import Contour from './Contour'

const bridge=(window as any).chrome?.webview
declare const WHALE_TOUR:boolean
const whaleTour=typeof WHALE_TOUR!=='undefined'&&WHALE_TOUR
const send=(action:string, args:Record<string,unknown>={})=>bridge?.postMessage({action,...args})
const labels:Record<string,string>={base:'底座',pcba:'主板组件',bolts:'紧固螺钉',sleeves:'隔套',carrier:'屏幕支架',tft:'显示屏',cover:'上盖',controls:'按键与旋钮',tool:'工具包络'}
const states:Record<string,string>={review:'需要复核',missing:'待补资料',reorder:'调整顺序后可装配',feasible:'指定顺序可行',infeasible_within_declared_scope:'装配受阻'}
const descriptions:Record<string,string>={D1:'J1 模型缺失测试',D2:'H5 孔位偏差测试'}
const hiddenDefault=['cover','controls','tool']
const icons:Record<string,typeof Box>={pcba:Cpu,tft:Monitor,bolts:CircleDot,tool:Wrench}
const number=(value:number)=>Number(value?.toFixed(3))
const filename=(path:string)=>path?.split(/[\\/]/).pop()

function Brand() {
  return <div className="brand row"><span><Layers3 size={23}/></span>AssemblyPilot</div>
}

function Blueprint(){
  return <svg className="blueprint" viewBox="0 0 520 340" fill="none" strokeWidth="1.5" aria-hidden>
    <defs>
      <pattern id="grid" width="28" height="16" patternUnits="userSpaceOnUse"><path d="M0 8L14 0L28 8L14 16Z" stroke="#bbd3f1" strokeWidth=".55"/></pattern>
      <linearGradient id="metal" x2=".8" y2="1"><stop stopColor="#fff"/><stop offset="1" stopColor="#c4dcfc"/></linearGradient>
      <linearGradient id="pcb"><stop stopColor="#267aee"/><stop offset="1" stopColor="#124aaf"/></linearGradient>
      <g id="layer"><rect width="245" height="145" rx="10"/>{[[14,14],[231,14],[14,131],[231,131]].map(([cx,cy])=><circle key={cx+':'+cy} cx={cx} cy={cy} r="5" fill="#f1f8ff"/>)}</g>
    </defs>
    <rect width="520" height="340" fill="url(#grid)" opacity=".65"/>
    <g transform="translate(246 154) scale(.95 .49) rotate(45) translate(-122 -72)" stroke="#678fd0">
      <use href="#layer" y="144" x="144" fill="#aac6e9"/>
      <use href="#layer" y="126" x="126" fill="url(#metal)"/>
      <rect x="149" y="147" width="199" height="103" rx="6" fill="#bad2ee"/>
      <use href="#layer" y="19" x="19" fill="#1a447e"/>
      <use href="#layer" y="10" x="10" fill="url(#pcb)" stroke="#91c5ff"/>
      <g transform="translate(10 10)" stroke="#8ac6ff" strokeWidth="2">
        {Array.from({length:8},(_,index)=><path key={index} d={`M22 ${45+index*7}h${46+index*4}l18 -18h${79-index*4}l15 15h32`}/>)}
        <rect x="91" y="39" width="59" height="59" rx="4" fill="#183968"/>
        {Array.from({length:11},(_,index)=><path key={index} d={`M${96+index*5} 31v8m0 60v8`}/>)}
        <rect x="22" y="23" width="44" height="17" rx="2" fill="#a5d5ff"/>
        <rect x="168" y="94" width="54" height="30" rx="2" fill="#143f80"/>
        <circle cx="204" cy="45" r="17" fill="#dbeafe"/>
      </g>
      <use href="#layer" y="-97" x="-97" fill="url(#metal)" fillOpacity=".9"/>
      <path d="M-69 -69H47V20H-69Z" fill="#8fb7e6"/><path d="M-63 -63H41V14H-63Z" fill="#355984"/>
      <circle cx="103" cy="-36" r="20" fill="#9ab9dd"/><circle cx="103" cy="-36" r="14" fill="white"/>
      <path d="M76 12h50M76 19h50M76 26h50"/>
      {[[14,14],[231,14],[14,131],[231,131]].map(([left,top])=><path key={left+':'+top} d={`M${left-124} ${top-124}l250 250`} stroke="#5486cc" strokeDasharray="6 8"/>)}
    </g>
  </svg>
}

function Home({projects}:{projects:any[]}){
  const [curve,setCurve]=useState(false)
  const [tutorial,setTutorial]=useState('')
  const tutorialVideo=useRef<HTMLVideoElement>(null)
  if(curve)return <Contour close={()=>{setCurve(false);send('home')}}/>
  return <main className="home"><div className="homeContent">
    <section className="hero">
      <Blueprint/>
      <div><small>ASSEMBLYPILOT　 /　 工作台</small>
      <h1>整机装配与制造</h1>
      <p>从板卡尺寸、结构试配到制造资料，逐项验证设计。</p>
      <div className="row"><button id="contour" className="primary" onClick={()=>setCurve(true)}><Layers3/>异形装配</button>
      <button onClick={()=>send("pick")}><FolderOpen/>常规 EDA 工程</button>
      <button onClick={()=>send("folder")}><Folder/>选择文件夹</button></div></div>
    </section>
    <div className="sectionTitle row"><h2>本地工程</h2><span className="count">{projects.length}</span><span className="spacer"/><small>项目数据保存在本机</small>
      {whaleTour&&<button id="whaleTour" className="mini tutorialButton" onClick={()=>setTutorial('whale')}><CirclePlay/>鲸拨实战</button>}
      <button className="mini tutorialButton" onClick={()=>setTutorial('tutorial')}><CirclePlay/>{whaleTour?'常规讲解':'使用讲解'}</button></div>
    {tutorial&&<Dialog title={tutorial==='whale'?'鲸拨 R2 · 从异形板到外壳复验':'使用讲解 · 装配与设计评审'} close={()=>setTutorial('')}>
      <video ref={tutorialVideo} src={tutorial+'.mp4'} controls autoPlay playsInline aria-label="AssemblyPilot 装配演示"/>
      <div className="row" style={{flexWrap:'wrap'}}><small>{tutorial==='whale'?'鲸拨 R2 · 中文旁白与字幕':'KeyMini · 中文字幕 · 无旁白'}</small>
        {(tutorial==='whale'?[['00:27 板框',26.67],['01:22 基础壳',82.17],['02:29 定制壳',149.25],['03:01 换件',181.17],['03:55 便携工程',235.09]] as const:
          [['01:19 导入零件',79],['02:25 混合补件',145],['03:03 闭盖验证',183],['04:18 确认导出',258]] as const).map(([title,time])=>
          <button key={time} className="mini" data-seek={time} onClick={()=>{if(tutorialVideo.current)tutorialVideo.current.currentTime=time}}>{title}</button>)}
      </div>
    </Dialog>}
    <section className="recent">
      {projects.map(item=><button className="project row" key={item.path} onClick={()=>item.exists?send('open',{path:item.path}):send('pick')}>
        <span className="projectIcon"><FileBox/></span>
        <span className="fileinfo"><strong>{item.name}</strong><small>{item.path}</small></span>
        <span className="spacer"/><span className="pill">{!item.exists?'重新关联':item.case?'方案 '+item.case:'选择方案'}</span><ChevronRight/></button>)}
      {!projects.length && <div className="empty"><FileBox/><strong>打开第一个工程</strong>选择 .eprj3 文件，并保留相邻的 pcb 和 sch 文件夹。</div>}
    </section>
    <p className="muted row"><Info/>异形装配支持单闭环直线与圆弧、便携 .apilot 工程。常规入口支持矩形及圆角矩形。</p>
  </div></main>
}

function Dialog({title,close,children}:{title:string,close:()=>void,children:React.ReactNode}){
  const dialog=useRef<HTMLDialogElement>(null)
  useEffect(()=>{dialog.current?.showModal()},[])
  return <dialog ref={dialog} onCancel={close}><div className="dialogTitle row"><h2>{title}</h2><span className="spacer"/><button className="bare" onClick={close} title="关闭"><X/></button></div>{children}</dialog>
}

function Comparison({history,current,compare,setCompare}:any){
  const previous=history[compare]
  if(!previous) return <div className="empty"><History/>切换方案或复验后可在这里对比结果。</div>
  const comparable=![current,previous].some(item=>['missing','review'].includes(item.status))
  const before=previous.findings??previous.problems,after=current.findings
  const changes=[
    [comparable?'已解决':'待核实',before.filter((value:string)=>!after.includes(value))],
    ['新增',after.filter((value:string)=>!before.includes(value))],
    ['仍存在',after.filter((value:string)=>before.includes(value))]]
  return <><h3>对照记录</h3><select value={compare} aria-label="对照记录" onChange={event=>setCompare(+event.target.value)}>
    {history.slice(1).map((item:any,index:number)=><option key={index} value={index+1}>{item.case||'板卡'}　{item.date}</option>)}
    </select><div className="compare row"><span>{previous.case||'板卡'}<br/>{states[previous.status]}</span><ArrowRight/><span>{current.case||'板卡'}<br/>{states[current.status]}</span></div>
    <p>批杆外径　{previous.tool??'—'} → {current.tool??'—'} mm</p>
    {(previous.bore||current.bore) && <p>H3 同轴孔　{previous.bore??'未检出'} → {current.bore??'未检出'} mm</p>}
    {changes.map(([label,items])=><section className="change" key={label}><h4>{label}　{items.length}</h4>{items.map((item:string)=><p key={item}>{item}</p>)}</section>)}
    <details><summary>历史工序</summary>{previous.steps.map((item:string)=><p key={item}>{item}</p>)}</details></>
}

function InputsPanel({data,selected,onPick}:any){
  const ref=selected.split(':')[1]
  const [part,setPart]=useState(ref in data.board.components?ref:Object.keys(data.board.components)[0])
  const entry=data.options.heights?.[part]
  useEffect(()=>{if(ref in data.board.components)setPart(ref)},[ref])
  const component=data.board.components[part]
  return <>
    <div className="row"><h3>电路板</h3><span className="spacer"/><button className="mini" onClick={()=>send("capture")} title="选择 lceda-pro.exe，在副本中回读工程"><Cable/>EDA 回读</button></div>
    <p>{[...data.board.size,data.board.thickness].map(number).join(' × ')} mm　·　{data.board.holes.length} 个安装孔</p>
    <details><summary>安装孔坐标（mm）</summary>{data.board.holes.map((hole:any)=><p key={hole.id}>{hole.xy.map(number).join(' , ')}　Ø{number(hole.diameter)}</p>)}</details>
    {component && <><h3>器件高度与来源</h3>
    <select aria-label="选择器件" value={part} onChange={event=>{setPart(event.target.value);onPick('pcba',event.target.value)}}>
      {Object.keys(data.board.components).map(name=><option key={name} value={name}>{name}　{data.parts[name]||''}</option>)}
    </select>
    <p>坐标　{component.xy.map(number).join(' , ')} mm</p>
    <form key={part+data.snapshot} onSubmit={event=>{
      event.preventDefault()
      const values=new FormData(event.currentTarget)
      send('height',{ref:part,value:values.get('height'),source:values.get('source')})
    }}>
      <div className="row"><input name="height" aria-label="高度 mm" type="number" step="any" min=".001" max="1000" defaultValue={entry?.height??data.models[part]?.height_mm} placeholder="高度 mm" required/><span>mm</span>
        <button type="submit" className="mini">确认高度</button></div>
      <input name="source" aria-label="尺寸来源" placeholder="填写实测或规格书来源" defaultValue={entry?.source||''} required/>
      <small>{entry?'已记录来源':data.models[part]?.source==='simplified_envelope'?'工程简化包络 · 待实测':'待核对'} · 高度用于内腔估算，缺失实体仍需补模</small>
      {data.suggestions?.[part]?.map((item:any)=><div key={item.source} className="hardware">
        <b>候选 {item.height} mm</b><small>{item.source}</small>
        <button type="button" className="mini" onClick={event=>{
          const form=event.currentTarget.form!
          form.querySelector<HTMLInputElement>('[name=height]')!.value=item.height
          form.querySelector<HTMLInputElement>('[name=source]')!.value=item.source
        }}>填入后核对</button></div>)}
    </form></>}
    <h3>结构件与模型</h3>
    {data.roles.map((role:string)=><button className="fileRow row" key={role} title={data.paths[role]||'选择 STEP'} onClick={()=>send("model",{role})}>
      {labels[role]}<span className="spacer"/><small>{filename(data.paths[role])||'关联 STEP'}</small><Plus/></button>)}
    <div className="row"><h3>物料表 · {data.bom.length} 行</h3><span className="spacer"/><button className="mini" onClick={()=>send('bom')}><FileSpreadsheet/>关联</button></div>
    <small>{data.bomFile||'支持 CSV、XLSX'}</small>
    {data.bom.map((row:any,index:number)=><div className="bom" key={index}><strong>{row.ref||'无位号'}　{row.sku||'编码待核'}</strong><small>{row.model}　{row.qty && `× ${row.qty}`}</small>
      {row.refs.filter((name:string)=>data.board.components[name]).map((name:string)=><button className="mini" key={name} onClick={()=>{setPart(name);onPick('pcba',name)}}>{name}</button>)}</div>)}
    <button className="full" onClick={()=>{if(confirm('清除本方案手动关联和尺寸，并恢复工程默认物料表？'))send('reset')}}>恢复本方案默认输入</button>
  </>
}

function Inspection({state,locate,onPick,selected,showCase,locateHit}:any) {
  const {data,current,result}=state
  const good=['feasible','reorder'].includes(current.status)
  const blocked=current.status==='infeasible_within_declared_scope'
  const toolHit=!!result.edges?.['T→S']
  const icon=good?<CircleCheck/>:<TriangleAlert/>
  const [role,label]=selected.split(':')
  const clearance=data.tool && data.clearance
  return <>
    <div className={'verdict '+(good?'good':blocked?'bad':'hold')}>
      <div className="row">{icon}<strong>{states[current.status]}</strong></div>
      <p>{good?'在指定方向和名义尺寸下，找到 '+current.legal.length+' 条可行顺序。':blocked?'在当前限定的装配路径中，没有可行顺序。':'补齐下方资料后，重新检查装配。'}</p>
    </div>
    {role && <div className="selection"><small>当前选中</small><strong>{labels[role]}　{label}</strong>
      {data.models[label] && <p>高度　{data.options.heights?.[label]?.height ?? data.models[label].height_mm ?? '—'} mm</p>}
      {role==='carrier' && <p>{result.edges?.['S→P']||'查看当前方案的装配步骤及工具路径。'}</p>}</div>}
    {!data.case && data.cases.length>0 && <button className="primary full" onClick={showCase}>选择装配方案<ChevronRight/></button>}
    {!blocked && current.problems.map((item:string,index:number)=><p className="problem" key={index}>{item}</p>)}
    {data.notes.filter((note:string)=>!current.problems.includes(note)).map((item:string)=><p key={item} className="problem">{item}</p>)}
    {data.axes.H3 && <><div className="row heading"><h3>H3 工具空间</h3><span className="spacer"/><small>{toolHit?'存在干涉':good?'可达':'待复核'}</small></div>
      <p>{toolHit?'支架遮挡锁紧路径。检查同轴避让孔与批杆直径，再核对支架滑入顺序。':good?'按建议顺序从上方锁紧 H3，沿原路径退刀。':'定位安装孔，核对工具与支架的位置。'}</p>
      <button className="full primary" onClick={locate}><Crosshair/>定位 H3</button>
      {toolHit && data.cases.includes('C2') && data.case!=='C2' && <button className="full" onClick={()=>send('case',{case:'C2'})}>切换至支架 C2 并复验<ArrowRight/></button>}
      {blocked && current.problems.map((item:string,index:number)=><p className="problem" key={index}>{item}</p>)}
      <details><summary>检查依据与批杆尺寸</summary>
        <p>孔心　{data.axes.H3.join(' , ')} mm</p>
        {clearance!=null && <p>同轴孔 Ø{data.bore} mm · 单侧名义余量 {clearance} mm</p>}
        <form key={data.snapshot} onSubmit={event=>{event.preventDefault();send('tool',{value:new FormData(event.currentTarget).get('diameter')})}}>
          <label>批杆外径（mm）</label><div className="row"><input type="number" min=".1" max="50" step="any" name="diameter" required defaultValue={data.tool}/><button className="mini">更新复验</button></div>
        </form>
        <small>夹头沿用工程值。结果仅适用于名义刚体与指定动作。</small>
        {Object.entries(result.mounts||{}).map(([name,entry]:any)=><p key={name}>{name}　孔轴余量 {number(entry.radial_mm)} mm</p>)}
      </details></>}
    {!!current.steps.length && <><h3>建议装配顺序</h3>
      <div className="timeline">{current.steps.slice(0,3).map((step:string,index:number)=><button key={step} onClick={()=>step.includes('H3')?locate():onPick(step.includes('主板')?'pcba':'carrier','')}><b>{index+1}</b>{step}</button>)}</div>
      <details><summary>补锁、合盖与检修</summary>{current.steps.slice(3).map((step:string,index:number)=><p key={index}>{index+4}　{step}</p>)}
      {Object.entries(result.service||{}).map(([key,item]:any)=><p key={key}>{key}　{item.state==='clear'?'可直接检修':item.state==='remove_S'?'需先拆支架':'需复核'}</p>)}</details></>}
    {result.trials && <details><summary>全部装配路径</summary>{Object.entries(result.trials).map(([order,trial]:any)=><div key={order}><h4>{order}　{trial.state==='clear'?'可行':trial.state==='blocked'?'受阻':'待复核'}</h4>
      {trial.steps.flatMap((step:any)=>step.hits).map((hit:any,index:number)=><div key={index}>
        <p>{hit.moving} / {hit.obstacle} · {hit.phase}<br/>{hit.bounds_xy?.map(number).join(' , ')} mm</p>
        {hit.bounds_xy && hit.z_range && <button className="mini" onClick={()=>locateHit(hit)}><ScanLine/>定位干涉范围</button>}</div>)}</div>)}
      <small>S 支架　P 主板　T 锁紧 H3</small></details>}
    <div className="meta">{current.origin}　·　{current.date}<br/>输入摘要　{current.snapshot.slice(0,16)}</div>
  </>
}

function App(){
  const [ai,setAi]=useState<any>(null)
  const [aiModels,setAiModels]=useState<Parts>({})
  const [baseline,setBaseline]=useState<Parts>({})
  const [config,setConfig]=useState<any>(null)
  const [skills,setSkills]=useState<any[]>([])
  const [progress,setProgress]=useState('')
  const [message,setMessage]=useState('')
  const [canStop,setCanStop]=useState(false)
  const [resources,setResources]=useState<any>(null)
  const [pilot,setPilot]=useState(false)
  const [trialDirty,setTrialDirty]=useState(false)
  const [projects,setProjects]=useState<any[]>([])
  const [state,setState]=useState<any>(null)
  const [parts,setParts]=useState<Parts>({})
  const [busy,setBusy]=useState('')
  const [error,setError]=useState('')
  const [stale,setStale]=useState(false)
  const [modal,setModal]=useState('')
  const [tab,setTab]=useState('检查')
  const [selected,setSelected]=useState('')
  const [hidden,setHidden]=useState<string[]>(hiddenDefault)
  const [focus,setFocus]=useState(0)
  const [hit,setHit]=useState<any>(null)
  const [exploded,setExploded]=useState(false)
  const [present,setPresent]=useState(false)
  const [tree,setTree]=useState(true)
  const [compare,setCompare]=useState(1)
  const [saved,setSaved]=useState('')
  const pending=useRef<Parts>({})
  const last=useRef('')
  const clearView=()=>{setExploded(false);setSelected('');setHidden(hiddenDefault);setFocus(0);setHit(null)}
  const home=()=>{setState(null);setAi(null);setPilot(false);setPresent(false);setModal('');setError('');setBusy('');last.current='';send('home')}
  const sendAI=(action:string,args:any={})=>{
    if(!action.startsWith('ai')){send(action,args);return}
    setProgress('正在处理…');setMessage('');setSaved('')
    setCanStop(['aiTest','aiRun','aiManual','aiReplace','aiFit','aiExport','aiImportParts','aiTrial','aiIdentify','aiParts','aiBoardOnly','aiComplete','aiSuggestParts'].includes(action))
    if(args.files){
      try{
        bridge.postMessageWithAdditionalObjects({action,drop:true,op:'append',token:ai?.token},args.files)
      }catch{setProgress('');setCanStop(false);setMessage('当前 WebView 无法拖入文件，请点击追加零件。')}
      return
    }
    send(action,{...args,token:ai?.token})
  }
  const aiModal=(name:string)=>{setMessage('');setModal(name);sendAI('aiSettings')}
  useEffect(()=>{
    if (!bridge) {setError('请从 AssemblyPilot.exe 打开本地工作台');return}
    let openAI=false
    let modelId=''
    const listener=({data:event}:any)=>{
      switch(event.kind){
        case 'aiSettings':setConfig(event.config);setSkills(event.skills);break
        case 'aiProgress':setProgress(event.text);break
        case 'aiResources':setResources(event);break
        case 'aiInfo':case 'aiError':setMessage(event.text);break
        case 'aiDone':setProgress('');setCanStop(false);break
        case 'aiState':
          if(modelId!==event.record.id){
            setAiModels(old=>event.reuseBoard&&old.board?{board:old.board}:{})
            setBaseline({});modelId=event.record.id
          }
          setAi(event);setPilot(true);break
        case 'aiBaseline':if(event.id===modelId)setBaseline(old=>({...old,[event.role]:event.parts}));break
        case 'aiMesh':if(event.id===modelId)setAiModels(old=>({...old,[event.role]:event.parts}));break
        case 'projects':setProjects(event.items);break
        case 'busy':setBusy(event.text);setError('');setSaved('');setStale(true);break
        case 'state':{
          setAi(null);setAiModels({});setBaseline({});setPilot(false);modelId='';setMessage('')
          openAI=!event.data.cases.length
          const project=event.data.project
          if(last.current!==project) {
            setTab('检查');clearView()
            if(!event.data.case && event.data.cases.length>1)setModal('方案')
          }
          last.current=project
          setHit(null)
          setState(event);setCompare(1);setParts({});pending.current={}
          setBusy('正在载入三维零件');break
        }
        case 'mesh':pending.current[event.role]=event.parts;break
        case 'ready':setParts({...pending.current});setBusy('');setStale(false)
          if(openAI){openAI=false;send('aiStart',{snapshot:event.snapshot})}
          break
        case 'waiting':setBusy('');setStale(false);setError(event.text);break
        case 'offline':case 'error':setProgress('');setBusy('');setError(event.text);setStale(event.kind==='offline'||!!event.stale);break
        case 'warning':setError(event.text);break
        case 'saved':setSaved(event.text);setError('');break
      }
    }
    bridge.addEventListener('message',listener)
    send('home')
    const keys=(event:KeyboardEvent)=>{if(event.key==='Escape')setPresent(false)}
    window.addEventListener('keydown',keys)
    return ()=>{bridge.removeEventListener('message',listener);window.removeEventListener('keydown',keys)}
  },[])
  const {data,current,history,result}=state||{}
  const onPick=(role:string,label:string)=>{
    setHit(null)
    setSelected(role+(label?':'+label:''))
    setHidden(old=>old.filter(value=>value!==role))
    if(tab!=='资料')setTab('检查')
  }
  const locate=()=>{setExploded(false);setHidden(['tft','controls','cover','tool']);setFocus(value=>value+1);onPick('bolts','H3')}
  const locateHit=(item:any)=>{clearView();setHidden(['tft','controls','cover','tool']);setHit(item)}
  const flip=(role:string)=>setHidden(old=>old.includes(role)?old.filter(value=>value!==role):[...old,role])
  const close=()=>setModal('')
  const save=(kind:string)=>send('export',{kind,name:[data.name,data.revision,data.case||'板卡'].join('-'),snapshot:data.snapshot,compare})
  const engineering={data,send,save,disabled:!!busy||stale}
  const inspect=(ref:string)=>{onPick('pcba',ref);setTab('资料')}
  return <>
    <header className="row">
      <Brand/><span className="divider"/>
      {state?<><button className="nav" disabled={trialDirty} onClick={home} title={trialDirty?'请先验证或撤销修改':'返回本地工程'}><ArrowLeft/>工程</button><ChevronRight className="dim"/>
      <strong>{data.name}</strong><span className="version">{data.revision}</span>
      {!pilot&&<button className="nav scheme" disabled={!!busy||!data.cases.length} onClick={()=>setModal('方案')}>方案 {data.case||'未选择'}<ChevronDown/></button>}</>:<span className="subtitle">智能整机装配与制造助手</span>}
      <span className="spacer"/>
      <button className="nav aiLaunch" disabled={!!progress||!!busy} onClick={()=>aiModal('AI 服务')}>AI 服务</button>
      <button className="nav" disabled={!!progress||!!busy} onClick={()=>aiModal('Skill 中心')}>Skill 中心</button>
      {state&&<button className="nav scheme" disabled={!!progress||!!busy||stale||trialDirty} onClick={()=>{
        if(pilot){setPilot(false);setMessage('')}else sendAI('aiStart',{snapshot:data.snapshot})
      }}>{pilot?'原工作台':'AI 工作台'}</button>}
      {state && !pilot && <><span className="holdTag">{data.whole&&!stale?<><CircleCheck/>整机已放行</>:<><TriangleAlert/>整机未放行</>}</span>
      <button className="nav" onClick={()=>setPresent(!present)} title={present?'退出演示':'演示视图'}>{present?<Minimize2/>:<Expand/>}<span>{present?'退出':'演示'}</span></button>
      <button className="primary" disabled={!!busy||stale} onClick={()=>setModal('导出')}><Download/>导出评审包</button></>}
      {!state && <small className="version">桌面预览版　0.7</small>}
    </header>
    {!state?<Home projects={projects}/>:pilot&&ai?<Pilot key={data.snapshot} {...{state,ai,parts,config,skills,message,baseline,resources}} models={aiModels} onDirty={setTrialDirty}
      send={sendAI} busy={progress||busy||(stale?'资料已变更，请重新打开工程':'')} settings={()=>aiModal('AI 服务')} stop={canStop?()=>send('aiCancel'):null}/>:<main className={'work '+(present?'present ':'')+(!tree?'compact':'')}>
      <section className="tree">
        <div className="row sectionTitle"><h3>装配结构</h3><span className="spacer"/><button className="bare" title="收起零件树" onClick={()=>setTree(false)}><PanelLeft/></button></div>
        <div className="assembly row"><Box/><strong>{data.name}</strong></div>
        <div className="components">{Object.keys(labels).filter(role=>data.paths[role]||role==='pcba').map(role=>{
          const Icon=icons[role]||Box
          const active=selected.split(':')[0]===role
          return <div key={role}>
            <div className={'part row '+(active?'active':'')+(hidden.includes(role)?' muted':'')}>
              <button className="bare partName" onClick={()=>onPick(role,'')}><Icon/>{role==='carrier' && data.case && !descriptions[data.case]?'支架 '+data.case:labels[role]}</button>
              <button className="bare eye" title={(hidden.includes(role)?'显示':'隐藏')+labels[role]} onClick={()=>flip(role)}>{hidden.includes(role)?<EyeOff/>:<Eye/>}</button>
            </div>
            {active && parts[role]?.length>1 && <div className="subparts">{parts[role].map(item=><button key={item.label} className={selected===role+':'+item.label?'active':''} onClick={()=>onPick(role,item.label)}>{item.label}</button>)}</div>}
          </div>})}</div>
        <div className="treeFoot">
          <div className="row"><Cpu/>PCB · {data.board.size.map(number).join(' × ')} mm</div>
          <p>{Object.keys(data.board.components).length} 个器件　·　{data.board.holes.length} 个安装孔</p>
          <button className="full" onClick={()=>setTab('资料')}><SlidersHorizontal/>管理输入资料</button>
        </div>
      </section>
      <section className="stage">
        {!tree&&!present && <button title="展开零件树" className="treeOpen" onClick={()=>setTree(true)}><PanelLeft/></button>}
        <Viewer key={data.project} {...{data,parts,selected,hidden,focus,exploded,onPick,hit,present,stale,result}} onFocus={locate} onReset={clearView}
          changeCase={()=>send('case',{case:'C2'})}
          designMode={tab==='结构' && !exploded && !focus && !hit}
          blocked={!!result.edges?.['T→S']} onExpand={()=>{setFocus(0);setHit(null);setExploded(!exploded);if(!exploded)setHidden(['tool'])}}/>
        <div className="stageNote"><strong>{descriptions[data.case]|| (data.case?'方案 '+data.case:'板卡预览')}</strong>
          <small>{hit?'红色为干涉范围包围盒':exploded?'分解视图 · 仅供查看':focus?'H3 工具路径 · 名义包络':tab==='结构'?'蓝色内腔 · 金色支撑 · 仅供参考':`${Object.keys(parts).length} 组模型 · 单位 mm`}</small></div>
      </section>
      <aside>
        <nav className="tabs row">{[['检查',ClipboardList],['对比',History],['资料',FileBox],['结构',Wrench],['制造',Folder]].map(([name,Icon]:any)=>
          <button key={name} className={tab===name?'active':''} onClick={()=>{if(name==='结构')clearView();setTab(name)}}><Icon/>{name}</button>)}</nav>
        <div className="pane" key={tab+data.project}>
          {stale && <p className="problem">当前资料待核对，以下为上次记录。</p>}
          {tab==='检查'?<Inspection {...{state,locate,selected,onPick,locateHit}} showCase={()=>setModal('方案')}/>:tab==='对比'?
            <Comparison {...{history,current,compare,setCompare}}/>:tab==='结构'?<Design key={data.snapshot} {...engineering} inspect={inspect}/>:
            tab==='制造'?<Manufacturing key={data.snapshot} {...engineering}/>:<InputsPanel key={data.case} {...{data,selected,onPick}}/>}
        </div>
        <div className="run"><button className="full" disabled={!!busy||!data.case} onClick={()=>send('run')}><RefreshCw/>重新计算当前方案</button></div>
      </aside>
      <footer className="row"><span className={'dot '+(stale?'pending':'')}/>{stale?'待复验':'自动监测中'}<span className="line"/>{data.drc===true?'PCB DRC 通过':data.drc===false?'PCB DRC 未通过':'EDA 回读待更新'}
        <span className="spacer"/><span className="hint">左键旋转　·　右键平移　·　滚轮缩放</span><span className="line"/>{current.origin}</footer>
    </main>}
    {(modal==='AI 服务'||modal==='Skill 中心')&&<Dialog title={modal} close={()=>{close();setMessage('')}}>
      {modal==='AI 服务'?<ServiceForm key={JSON.stringify(config)} config={config} send={sendAI} busy={!!progress}/>:<SkillCenter skills={skills} send={sendAI}/>}
      {(progress||message)&&<div className="aiStatus" role="status">{progress||message}{canStop&&<button onClick={()=>send('aiCancel')}>停止</button>}</div>}
    </Dialog>}
    {!modal&&!pilot&&progress&&<div className="toast row" role="status"><RefreshCw className="spin"/>{progress}</div>}
    {!modal&&!pilot&&!progress&&message&&<div className="toast warn row">{message}<button className="bare" onClick={()=>setMessage('')}><X/></button></div>}
    {(busy||error||saved) && <div className={'toast row '+(error?'warn':'')} role="status">
      {error?<TriangleAlert/>:busy?<RefreshCw className="spin"/>:<CircleCheck/>}
      <span>{error||busy||'已导出至 '+saved}</span>
      {error && state && <button className="mini" onClick={()=>send("open",{path:data.project})}>重新打开</button>}
      {!busy && <button className="bare" title="关闭提示" onClick={()=>{setError('');setSaved('')}}><X/></button>}
    </div>}
    {state && modal==='方案' && <Dialog title="选择装配方案" close={close}>
      <p>选择当前工程使用的支架与工序。切换后自动复验，原有记录保留。</p>
      <div className="choices">{data.cases.map((name:string)=><button key={name} className={data.case===name?'active':''} onClick={()=>{close();send('case',{case:name})}}>
        <Box/><b>{name}</b>{descriptions[name]||'支架 '+name}<span className="spacer"/>{name===data.case?<CircleCheck/>:<ChevronRight/>}</button>)}</div></Dialog>}
    {state && modal==='导出' && <Dialog title="导出评审资料包" close={close}>
      <div className="verdict hold"><div className="row"><TriangleAlert/><strong>仅供评审 · 未放行制造</strong></div><p>{data.name}　/　{data.revision}　/　{data.case||'板卡'}</p></div>
      <p>包含离线报告、复验记录、输入索引、版本差异及待确认清单。无生产文件。</p>
      {history[compare] && <p>对照记录　{history[compare].case}　{history[compare].date}</p>}
      <button className="primary full" disabled={stale||!!busy} onClick={()=>{save('review');close()}}><Download/>保存 ZIP</button>
      <button className="full" onClick={()=>{close();setPresent(false);setTab('制造')}}>查看五类制造资料<ChevronRight/></button>
    </Dialog>}
  </>
}

createRoot(document.getElementById('root')!).render(<App/>)
