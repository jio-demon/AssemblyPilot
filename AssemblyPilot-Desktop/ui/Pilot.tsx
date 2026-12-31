import React,{useEffect,useState} from 'react'
import {Box,Check,Download,Eye,EyeOff,Lock,LockOpen,Pause,Play,Settings2,Sparkles,X} from 'lucide-react'
import Viewer from './Viewer'
import TrialPanel from './TrialPanel'
import './pilot.css'

const tasks:Record<string,string>={analyze:'分析工程',parts:'补齐缺件',board:'生成主板',shell:'生成壳体',assembly:'生成整机',verify:'规划与验证',optimize:'自动优化',pcb:'PCB 建议',manual:'本地修改',fit:'智能外壳',trial:'导入件试装',hybrid:'混合装配'}
const roles:Record<string,string>={board:'主板组件',mechanical:'导入机械件',base:'底壳',supports:'隔柱',fasteners:'紧固件',brackets:'支架',lid:'上盖与控件',knobs:'旋钮',nuts:'螺母'}
const fields:Record<string,string>={wall:'壁厚',side:'侧隙',top:'顶隙',stand:'隔柱高',radius:'圆角',screw:'螺钉直径',driver:'批杆直径',vents:'散热孔数',openings:'开孔',sizes:'器件尺寸',order:'装配顺序',nuts:'螺母',washers:'垫片',mount:'底部安装孔',brackets:'支架',confirmed:'确认记录',sources:'尺寸来源',full:'整机'}
const tolerances:Record<string,string>={shellTol:'壳体偏差',pcbTol:'板件偏差',placementTol:'定位偏差',clearance:'目标净隙'}
Object.assign(fields,tolerances,{shaftGap:'控件径向隙',cornerPads:'无孔板四角垫块',through:'贯穿锁盖',slots:'位置清单'})
const fmt=(values:number[])=>values.map(value=>Number(value.toFixed(3))).join(' × ')
const toggle=(items:string[],key:string)=>items.includes(key)?items.filter(item=>item!==key):[...items,key]
const stages=['导入工程','导入零件','AI 识别','自动配合','试组装','干涉与公差','自动优化','确认导出']
const stageTabs=['助手','试装','试装','试装','试装','验证','试装','历史']
const batchKey=(items:any[])=>JSON.stringify(items.map(item=>[item.instance,item.sha,item.name,item.spec]))

function PoseChange({label,delta,focus}:any){
  const {before,after}=delta
  const [oldPose,newPose]=[before,after].map(item=>item&&`${item.name} · ${item.target||'板框'} · ${fmt(item.angles)}° · ${fmt(item.translation)} mm`)
  return <button className="aiIssue" onClick={()=>focus(label)}><b>{label} · {before&&after?(before.sha===after.sha?'配合变化':'模型替换'):after?'新增':'移除'}</b>
    {oldPose&&<small>原　{oldPose}</small>}{newPose&&<small>新　{newPose}</small>}</button>
}

export function ServiceForm({config,send,busy}:any){
  if(!config)return <p>正在读取本机设置…</p>
  return <form className="aiConfig" autoComplete="off" onSubmit={event=>{
    event.preventDefault()
    const form=event.currentTarget
    send('aiConfig',Object.fromEntries(new FormData(form)))
    ;(form.elements.namedItem('key') as HTMLInputElement).value=''
  }}>
    <label>接口地址<input required name="address" type="url" defaultValue={config.address}/></label>
    <small>可填写服务根地址、/v1、/chat/completions 或 /responses。局域网示例为 http://192.168.1.100:11434/v1。</small>
    <p>HTTP 会明文传输 API Key 和工程资料，仅限本机和可信局域网私有 IP。公网请使用 HTTPS。</p>
    <label>API Key<input type="password" name="key" autoComplete="new-password" placeholder={config.configured?'已加密保存，留空沿用当前地址密钥':'输入 API Key'}/></label>
    <label>模型名称<input required name="model" defaultValue={config.model} placeholder="填写服务商提供的模型 ID"/></label>
    <label>返回格式<select name="mode" defaultValue={config.mode}>
      <option value="auto">JSON 对象 · 不支持时尝试文本</option><option value="text">文本 JSON</option><option value="tool">Chat Completions 工具参数</option>
    </select></label>
    <p>测试使用当前填写的配置，不保存、不发送工程，可能产生费用。密钥由 Windows 当前账户保护。</p>
    <div className="row"><button disabled={busy} className="primary">保存设置</button>
      <button type="button" disabled={busy} onClick={event=>{
        const form=event.currentTarget.form!
        if(form.reportValidity())send('aiTest',Object.fromEntries(new FormData(form)))
      }}>测试连接</button>
      <button type="button" className="bare" disabled={busy||!config.configured} onClick={()=>send('aiConfig',{clear:true})}>清除配置</button></div>
  </form>
}

function PcbChoice({proposal,send,busy}:any){
  const [mode,setMode]=useState('preview')
  const [client,setClient]=useState(true)
  return <section className="verdict">
    <strong>PCB 变更预览</strong><p>{proposal.reason}</p>
    {proposal.diffs.map((item:any)=><p key={item.label}>{item.label}　{fmt(item.before)} → {fmt(item.after)} mm</p>)}
    <b>影响网络　{proposal.affectedNets.join('、')||'未识别'}</b>
    {proposal.warnings.map((text:string)=><p key={text}>{text}</p>)}
    <select value={mode} onChange={event=>setMode(event.target.value)}><option value="preview">仅预览</option>
      <option value="layout">修改布局，保留原走线</option><option value="route">尝试局部重新布线</option></select>
    {mode!=='preview'&&<><label><input type="checkbox" checked={client} onChange={()=>setClient(!client)}/> 选择 EDA 客户端回读并检查 DRC</label>
      <p>{client?'客户端检查不通过时不保存副本。':'离线副本尚未进行整板 DRC 和客户端回读。'}仅写新目录，请复核差分、高速及铺铜。</p>
      <button className="primary full" disabled={busy} onClick={()=>send('aiApply',{mode,client,confirmed:true})}>确认上述变更并选择副本位置</button></>}
    <button className="full" disabled={busy} onClick={()=>send('aiDismiss')}>关闭预览</button>
  </section>
}

function FitReport({fit,focus}:any){
  if(!fit)return null
  const rows=[...fit.rows].sort((first,second)=>first.worst-second.worst)
  return <section className="fitReport">
    <h3>公差分析 · {rows.length?`${fit.risks} 项余量不足`:'暂无可计算的配合'}</h3>
    <p>目标净隙 {fit.target} mm。最坏间隙按名义值减去单侧偏差之和计算。{fit.trial?'仅计算已识别的螺杆与板孔、旋钮与轴的径向余量，不含其余配合。':'外壁按平面包络估算，未扣除开孔，圆角和实际接触以几何检查为准。'}</p>
    {fit.trial&&!rows.length&&<p>未识别可计算的轴孔配合，暂无公差结论。</p>}
    {!!rows.length&&<div className="fitRow"><b>位置 · mm</b><span>名义</span><span>扣减</span><span>最坏</span></div>}
    {rows.map((row:any)=><button key={row.name+row.ref} className={'fitRow'+(row.risk?' risk':'')} onClick={()=>focus(row.ref)}
      title={row.risk?`差 ${row.deficit.toFixed(3)} mm`:'满足当前预算'}>
      <span>{row.risk?'! ':''}{row.name} · {row.ref}</span>
      {[row.nominal,row.loss,row.worst].map((value,index)=><span key={index}>{value.toFixed(3)}</span>)}
    </button>)}
    {Object.entries(fit.required).map(([key,value])=><p key={key}>建议{fields[key]}至少 {String(value)} mm</p>)}
    {fit.vents.length>0&&<p>已布置 {fit.vents.length} 个散热孔</p>}
  </section>
}

function Editor({record,board,selected,send,limits,locks,busy}:any){
  const params=record.params
  const ref=selected
  const item=board.components[ref]
  const evidence=record.evidence[ref]
  const lock=(key:string)=><button type="button" className="bare" title={locks.includes(key)?'解除锁定':'锁定参数'}
    onClick={()=>send('aiLock',{locks:toggle(locks,key)})}>{locks.includes(key)?<Lock/>:<LockOpen/>}</button>
  const [invalid,setInvalid]=useState('')
  const input=(key:string)=><div className="row aiField" key={key}><label htmlFor={'ai-'+key}>{fields[key]}</label>
    <input type="number" id={'ai-'+key} name={key} min={limits[key][0]} max={limits[key][1]} step={key==='vents'?1:'any'} required disabled={locks.includes(key)} defaultValue={params[key]}/>{lock(key)}</div>
  return <fieldset disabled={busy}>
    {item&&evidence&&<>
      <h3>{ref} · {item.footprint}</h3>
      <p>{item.layer===2?'底面':'顶面'}　{item.angle}°　{item.pads.length} 焊盘　{item.material.sku}</p>
      <p>{evidence.source}　{evidence.review?'待确认':'已确认'}<br/>世界包围盒　{fmt(evidence.size)} mm</p>
      <details><summary>坐标与物料依据</summary><p>{fmt(item.xy)} mm　{item.material.model||item.device}　{item.material.note}</p>
        {item.pads.map((pad:any,index:number)=><p key={index}>{pad.pin}　{pad.net}　{fmt(pad.xy)}</p>)}</details>
      <form onSubmit={event=>{
        event.preventDefault()
        const values=new FormData(event.currentTarget)
        send('aiManual',{patch:{sizes:{[ref]:values.getAll('dim').map(Number)},sources:{[ref]:values.get('source')}}})
      }}>
        <div className="row">改为局部长宽高包络 {lock('sizes')}</div>
        <div className="row">{(params.sizes[ref]??evidence.localSize??evidence.size).map((value:number,index:number)=>
          <input type="number" aria-label={['长','宽','高'][index]} key={index} required min=".05" max="1000" step="any" name="dim" defaultValue={value}/>)}</div>
        <input required name="source" placeholder="实测或规格依据" maxLength={300}/>
        <div className="row"><button disabled={locks.includes('sizes')}>试改尺寸</button>
          <button type="button" disabled={locks.includes('sizes')} onClick={()=>send('aiReplace',{ref})}>替换 STEP</button></div>
      </form>
      <button className="full" disabled={!record.id} onClick={()=>send('aiManual',{patch:{confirmed:toggle(params.confirmed,ref)}})}>{evidence.review?'确认尺寸与位姿':'撤销确认'}</button>
    </>}
    <h3>结构参数 · mm</h3>
    <form onSubmit={event=>{
      event.preventDefault()
      const values=new FormData(event.currentTarget),patch:any={}
      for(const key of Object.keys(limits))if(!locks.includes(key))patch[key]=Number(values.get(key))
      for(const key of ['nuts','washers','mount','cornerPads'])if(!locks.includes(key))patch[key]=values.has(key)
      try{
        for(const key of ['openings','brackets','order'])if(!locks.includes(key)){
          patch[key]=JSON.parse(String(values.get(key)))
          if(key==='openings')for(const id of Object.keys(params.openings))if(!(id in patch[key]))patch[key][id]=null
        }
        setInvalid('')
        send('aiManual',{patch,full:true})
      }catch{setInvalid('请检查开孔、支架和装配顺序的 JSON 格式')}
    }}>
      {Object.keys(limits).filter(key=>!(key in tolerances)).map(input)}
      <h3>装配公差 · mm</h3>
      <p>填写单侧最大偏差和装配后所需的净空。默认值仅供试算，请按供应商和工艺数据调整。</p>
      {Object.keys(tolerances).map(input)}
      {['nuts','washers','mount','cornerPads'].map(key=><div className="row" key={key}><label><input name={key} type="checkbox" disabled={locks.includes(key)} defaultChecked={params[key]}/> {fields[key]}</label>{lock(key)}</div>)}
      {['openings','brackets','order'].map(key=><details key={key}><summary>{fields[key]} · JSON</summary>
        <div className="row">{lock(key)}{locks.includes(key)?'已锁定':'可编辑'}</div>
        <textarea rows={6} name={key} disabled={locks.includes(key)} defaultValue={JSON.stringify(params[key],null,2)}/></details>)}
      {invalid&&<p className="problem">{invalid}</p>}
      <button className="primary full">生成整机候选并验证</button>
    </form>
  </fieldset>
}

export default function Pilot({state,ai,models,parts,send,config,skills,busy,settings,message,stop,baseline,resources,onDirty}:any){
  const {record,board,candidate,current,history,proposal,copy,dialogue}=ai
  const [tab,setTab]=useState('助手')
  const [stage,setStage]=useState(0)
  const [view,changeView]=useState<Record<string,string>>({})
  const [detail,setDetail]=useState(()=>localStorage.getItem('lightPreview')==='1')
  const [section,setSection]=useState(false)
  const [opaque,setOpaque]=useState(true)
  const [usage,setUsage]=useState<number[]>([])
  useEffect(()=>{if(resources)setUsage(old=>[...old.slice(-39),resources.private])},[resources])
  const [selected,setSelected]=useState(Object.keys(board.components)[0]||'')
  const [filter,setFilter]=useState('')
  const [hidden,setHidden]=useState<string[]>([])
  const [conflict,setConflict]=useState<string[]>([])
  const [expanded,setExpanded]=useState(false)
  const [text,setText]=useState('')
  const [edits,setEdits]=useState<Record<string,any>>({})
  const batchId=batchKey(ai.batch)
  const sameBatch=!!record.trial&&batchId===batchKey(record.trial.batch)
  const applied:Record<string,any>={}
  for(const item of ai.batch){
    const old=record.trial?.batch.find((entry:any)=>entry.instance===item.instance)
    const spec=old&&record.trial.manual?.[old.id]
    if(spec){
      applied[item.id]={...spec}
      if(old.sha!==item.sha)delete applied[item.id].locked
    }
  }
  const dirty=JSON.stringify(edits)!==JSON.stringify(applied)
  useEffect(()=>{onDirty(dirty);return ()=>onDirty(false)},[dirty,onDirty])
  useEffect(()=>{setEdits(applied);changeView({})},[batchId,record.id])
  const mismatch=!!record.trial&&!sameBatch
  const unverified=dirty||mismatch
  const names=Object.fromEntries((record.trial?.batch??[]).map((item:any)=>[item.id,item.name]))
  const [extras,setExtras]=useState<string[]>([])
  const [clock,setClock]=useState(-1)
  const [playing,setPlaying]=useState(false)
  const [compare,setCompare]=useState(false)
  const original={...baseline,...Object.fromEntries((ai.shared??[]).map((role:string)=>[role,models[role]]))}
  const before=compare&&!!candidate&&!proposal&&!!original.board
  const report=record.report
  const demo=!report?.motions.length&&!!report?.demo?.length
  const motions:any[]=unverified?[]:demo?report.demo:report?.motions??[]
  const duration=motions.reduce((total,step)=>total+step.duration,0)
  useEffect(()=>{setClock(-1);setPlaying(false);setConflict([]);setHidden([]);setExpanded(false);setCompare(false)},[record.id,proposal?.summary,candidate,batchId])
  useEffect(()=>{
    if(!playing)return
    const start=performance.now()-Math.max(0,clock)
    const timer=setInterval(()=>{
      const time=performance.now()-start
      setClock(Math.min(time,duration))
      if(time>=duration)setPlaying(false)
    },40)
    return ()=>clearInterval(timer)
  },[playing,duration])
  const pilot:any={conflict,review:record.evidence,proposal,stand:record.id?record.params.stand:0,poses:record.trial?.poses}
  let title=''
  if(clock>=0){
    pilot.shifts={}
    let elapsed=clock
    for(const step of motions){
      if(elapsed<0)break
      title=step.title
      const progress=Math.min(1,elapsed/step.duration)
      if(step.tool){
        if(progress<1)pilot.tool={...step,shift:Math.abs(1-progress*2)*step.offset[2]}
      }else pilot.shifts[step.id]=step.offset.map((value:number)=>(1-progress)*value)
      elapsed-=step.duration
    }
  }
  const bounds={...state.data.bounds}
  if(!before)for(const [ref,entry] of Object.entries<any>(record.evidence)){
    const xy=board.components[ref].xy
    bounds[ref]=[-1,1].map(sign=>xy.map((value:number,axis:number)=>value+sign*entry.size[axis]/2))
  }
  const data={...state.data,board,bounds,pilot:before?{conflict:[],review:{}}:pilot,key:before?current:record.id||state.data.key,axes:{}}
  const visibleParts=before?original:record.id?models:parts.pcba?{pcba:parts.pcba}:{}
  const pick=(role:string,label:string)=>{
    setSelected(label);setHidden(toggleOff=>toggleOff.filter(key=>key!==role))
    if(before)return
    if(board.components[label])setTab('参数')
    if(role==='mechanical'){setTab('试装');setStage(3)}
  }
  const selectedRole=report?.byLabel[selected]??'pcba'
  const reviewed:string[]=ai.reviews?.[record.id]??[]
  const pending=Object.values(record.evidence).filter((item:any)=>item.review).length+Object.keys(names).filter(label=>!reviewed.includes(label)).length
  const shown=before?current:record.id
  const version=(before||!candidate?'当前':'候选')+' '+shown.slice(0,7)
  const navigate=(index:number)=>{
    setStage(index)
    setTab(index===6&&!ai.batch.length?'助手':stageTabs[index])
    if(index!==7)setCompare(false)
  }
  const draft:Record<string,any>={}
  if(dirty&&sameBatch)for(const [id,pose] of Object.entries<any>(record.trial.poses)){
    const spec=edits[id]??{},old=applied[id]??{}
    const shift=[0,1,2].map(axis=>Number(spec.offset?.[axis]??0)-Number(old.offset?.[axis]??0))
    const yaw=(spec.yaw??pose.angles[2])-pose.angles[2]
    if(shift.some(Boolean)||yaw||!!spec.flip!==!!old.flip)draft[id]={shift,yaw,flip:!!spec.flip!==!!old.flip,angle:pose.angles[2]}
  }
  Object.assign(pilot,{draft,view,section,detail,opaque,through:record.params.through})
  const quick=()=>{
    navigate(4)
    if(!config?.configured){settings();return}
    if(!ai.batch.length)send('aiImportParts',{remote:true,text})
    else send('aiTrial',{remote:true,manual:Object.fromEntries(Object.entries(edits).map(([id,spec])=>[id,spec.offset?{...spec,offset:spec.offset.map(Number)}:spec])),text})
  }
  const status=(label:string)=>{
    const issues=report?.issues.filter((item:any)=>[item.moving,item.fixed].includes(label))??[]
    return issues.some((item:any)=>item.state==='blocked')?'受阻':issues.length?'待复核':'几何通过'
  }
  const labels:Record<string,string>=report?.byLabel??Object.fromEntries(Object.keys(board.components).map(ref=>[ref,'board']))
  const query=filter.trim().toLowerCase()
  const matches=Object.keys(labels).filter(label=>{
    const item=board.components[label]
    return !query||[label,names[label],item?.footprint,item?.device,item?.material.sku].some(value=>value?.toLowerCase().includes(query))
  })
  const summary=report?`${report.blocked} 处受阻 · ${report.unchecked} 项未检查${report.fit?.rows.length?` · ${report.fit.risks} 项公差风险`:''} · ${pending} 件待确认`:'导入完成 · 尚未生成候选'
  const integrity=report?.integrity
  const gaps=integrity?Object.keys(integrity.missing):[]
  const completeness=integrity&&<div className="integrity aiAnswer">
    <b>装配完整性 · {integrity.covered}/{integrity.required} 个位置已有件</b>
    <p>{gaps.length?'缺少：'+Object.values(integrity.missing).join('、'):'已覆盖清单，不代表可制造。'}</p>
    {integrity.review.map((reason:string)=><small key={reason}>{reason}<br/></small>)}
    {record.trial&&tab==='验证'&&<fieldset disabled={!!busy||unverified||before||!!proposal}>
      <p>保留导入件和位姿，按当前参数补空位。每次生成新候选。</p>
      <button className="full" onClick={()=>send('aiComplete',{id:record.id,mode:'local'})}>按原参数补齐 · 本地</button>
      <button className="full primary kit" disabled={!board.holes.length||Object.values<any>(record.trial.poses).some(pose=>['base','lid','screw'].includes(pose.role))}
        onClick={()=>send('aiComplete',{id:record.id,mode:'kit'})}>贯穿锁盖 · M2 套件</button>
      <small>套件改用 M2、压柱、垫圈、底部螺母；默认按键孔 Ø12，顶面排针开窗。已有壳体或螺钉时不可用。</small>
      {!!gaps.length&&<><textarea rows={2} value={text} onChange={event=>setText(event.target.value)} placeholder="补件要求（发送板卡摘要、占位及缺件清单）"/>
        <button disabled={!config?.configured} onClick={()=>send('aiSuggestParts',{id:record.id,text})}>AI 建议补件清单</button>
        {ai.suggestion?.base===record.id&&<><p>{ai.suggestion.summary}</p>
          <p>{ai.suggestion.parts.map((key:string)=>integrity.missing[key]).join('、')||'无新增件'}</p>
          {!!Object.keys(ai.suggestion.openings).length&&<p>新增开孔 mm：{JSON.stringify(ai.suggestion.openings)}</p>}
          <button disabled={!ai.suggestion.parts.length} className="primary" onClick={()=>send('aiComplete',{id:record.id,mode:'ai',confirmed:true})}>确认补件并复验</button></>}</>}
    </fieldset>}
  </div>
  const smart=<button className="primary full" disabled={!!busy||dirty} onClick={()=>send('aiFit')}>智能外壳与自动避让 · 本地</button>
  const active=tab==='参数'?-1:tab==='历史'?7:tab==='验证'?5:tab==='助手'?(stage===6?6:0):stageTabs[stage]==='试装'?stage:1
  const metric=(item:any)=>item?`${item.blocked} 受阻 · ${item.unchecked} 未检查 · ${item.fitCount?`${item.risks} 公差风险`:'暂无公差结论'}`:'工程输入'
  return <main className="work aiDesk">
    <div className="workflow" aria-label="装配流程">
      {stages.map((name,index)=><button key={name} aria-current={active===index?'step':undefined} onClick={()=>navigate(index)}>
        <span>{index+1}</span>{name}</button>)}
      <button className="primary" disabled={!!busy||!!proposal} onClick={quick}
        title="发送零件特征、板框和配合反馈至已配置的 AI 服务，最多两轮 AI 请求">一键智能试装</button>
    </div>
    <section className="tree"><div className="sectionTitle row"><Box/><b>装配结构</b></div>
      <button className="addParts mini" onClick={()=>navigate(1)}>＋ 零件管理 · {ai.batch.length} 件</button>
      <div className="aiSearch"><input type="search" value={filter} onChange={event=>setFilter(event.target.value)}
        aria-label="搜索装配结构" placeholder="查位号、封装或料号"/></div>
      <div className="components">
        {!matches.length&&<p className="muted">未找到匹配的零件</p>}
        {Object.keys(roles).filter(role=>matches.some(label=>labels[label]===role)).map(role=><section key={role}>
          <div className="row aiGroup">{roles[role]}<span className="spacer"/>
            <button className="bare" title="显示或隐藏" onClick={()=>setHidden(toggle(hidden,record.id?role:'pcba'))}>{hidden.includes(record.id?role:'pcba')?<EyeOff/>:<Eye/>}</button></div>
          {matches.filter(label=>labels[label]===role).map(label=><button key={label} className={'aiPart '+(selected===label?'active':'')} onClick={()=>pick(record.id?role:'pcba',label)}>
            {label} {names[label]}<span className="spacer"/>{names[label]?<small>{status(label)}<br/>{reviewed.includes(label)?'已确认':'待确认'}</small>:record.evidence[label]?.review&&<small>待确认</small>}</button>)}
        </section>)}
      </div>
      <div className="treeFoot"><b>{board.name}　{fmt(board.size)} mm</b><p>{board.holes.length} 安装孔 · {data.bom.length} 行 BOM</p>
        <div className="row">{[['bom','BOM'],['model','主板 STEP'],['capture','回读']].map(([action,name])=><button className="mini" key={action} disabled={!!busy||dirty} onClick={()=>send(action,{role:'pcba'})}>{name}</button>)}</div></div>
    </section>
    <section className="stage">
      <Viewer {...{data,parts:visibleParts,selected:selectedRole+':'+selected,hidden,exploded:expanded,onPick:pick}}
        designMode={false} present={false} result={state.result} stale={false} changeCase={()=>{}} focus={0} hit={null} blocked={false} onFocus={()=>{}}
        onReset={()=>{setExpanded(false);setHidden([]);setConflict([]);changeView({});setSection(false)}} onExpand={()=>setExpanded(!expanded)}/>
      <div className="sceneTools">
        <button className="mini" disabled={before} onClick={()=>setSection(!section)}>{section?'退出剖切':'中心剖切'}</button>
        <button className="mini" disabled={before} onClick={()=>setOpaque(!opaque)}>{opaque?'透明上盖':'实心上盖'}</button>
        <button className="mini" disabled={before} onClick={()=>{setOpaque(true);setSection(false);setHidden([]);setExpanded(false);changeView({});setPlaying(false);setClock(-1);setConflict([])}}>成品视图</button>
        <button className="mini" onClick={()=>{changeView({});setHidden([])}}>全部显示</button>
      </div>
      <div className="aiCaption"><b>{proposal?'PCB 差异预览':before?'对照 · 当前方案':candidate?'候选方案':record.id?'当前方案':'工程输入'}　{(before?current:record.id).slice(0,7)}</b>
        {dirty&&<small className="trialWarn">{Object.keys(draft).length?'位姿预览 · 以零件中心近似旋转，尚未重新配合':'配合修改尚未应用'}，下方为原验证结果</small>}
        {mismatch&&<small className="trialWarn">图中仍是此前批次，请重新试装或载入图中批次</small>}
        <small>{proposal?'蓝色板框 · 橙色为目标位置':before?'对照视图，右栏数据属于候选':summary}</small>
        {!!gaps.length&&!before&&record.full&&<button className="mini" onClick={()=>navigate(5)}>缺 {gaps.length} 项 · 查看完整性与补件</button>}
        {candidate&&!proposal&&original.board&&<button className="mini" disabled={!!busy||dirty} onClick={()=>{setClock(-1);setPlaying(false);setCompare(!before)}}>{before?'查看候选':'对照当前方案'}</button>}
        {demo&&!before&&<small className="trialWarn">演示路径存在受阻或未核实项，不能据此装配</small>}
        {duration>0&&!proposal&&!before&&<div className="row"><button className="mini" onClick={()=>{if(clock===duration)setClock(0);setPlaying(!playing)}}>{playing?<Pause/>:<Play/>}{playing?'暂停':demo?'演示回放':'回放'}</button>
          {clock>=0&&<><input type="range" aria-label="装配进度" value={clock} min={0} max={duration} onChange={event=>{setPlaying(false);setClock(+event.target.value)}}/>
            <button className="bare" title="结束回放" onClick={()=>{setPlaying(false);setClock(-1)}}><X/></button></>}</div>}
        {title&&<small>{title}</small>}
      </div>
    </section>
    <aside>
      <nav className="tabs row">{['助手','参数','验证','历史','试装'].map(name=><button key={name} className={tab===name?'active':''} onClick={()=>{setTab(name);setStage(name==='试装'?1:0)}}>{name}</button>)}</nav>
      {candidate&&<div className="aiAccept"><div className="row"><b>候选 {candidate.slice(0,7)}</b><span className="spacer"/>
        <button disabled={!!busy||dirty} className="mini" onClick={()=>send('aiChoose',{id:''})}>拒绝</button>
        <button disabled={!!busy||unverified||before||!!proposal} className="primary mini" onClick={()=>send('aiAccept',{id:candidate})}><Check/>接受</button></div>
        <small>{Object.keys(record.changes).map(key=>fields[key]||key).join('、')||'生成模型'} · 仅供评审</small></div>}
      {dirty&&<div className="aiStatus">修改未验证<button disabled={!!busy} onClick={()=>setTab('试装')}>去试装</button><button disabled={!!busy} onClick={()=>setEdits(applied)}>撤销修改</button></div>}
      <div className="pane" key={tab+stage}>
        {tab==='助手'&&<>
          {stage===6?<section className="aiAnswer"><b>参数外壳优化</b><p>可使用本地避让或提交要求给 AI。导入已有零件后可单独优化机械件配合。</p></section>:
          <section className="projectSummary"><b>{board.name}</b> · {fmt(board.size)} mm<p>{data.paths.pcba?'已关联主板 STEP':'使用推断主板'} · {board.holes.length} 个安装孔</p>
            <small>主板 STEP 可在左下角关联。自带外壳请添加零件，需要新外壳可直接使用智能外壳。</small></section>}
          <div className="row"><Sparkles/><b>AI 装配助手</b><span className="spacer"/><button className="mini" onClick={settings}><Settings2/>AI 服务</button></div>
          <p className="aiIntro">{config?.configured?config.model+' · '+config.address:'未配置服务，可先在本地生成模型。'}</p>
          <button className="primary full" onClick={()=>navigate(1)}>添加零件与试装 {ai.batch.length?`· ${ai.batch.length} 件`:''}</button>
          {record.trial?<button className="full" disabled={!!busy||dirty} onClick={()=>send('aiBoardOnly')}>生成仅含主板的新候选</button>:<>
          <div className="aiTasks"><button disabled={!!busy||dirty} onClick={()=>send('aiManual',{patch:{},full:false})}>本地主板</button>
            <button disabled={!!busy||dirty} onClick={()=>send('aiManual',{patch:{},full:true})}>本地整机</button></div>
          {smart}
          <p>按突出器件和公差调整内腔，尝试识别 USB 与 LED 阵列。保留已锁参数及已有开孔。</p>
          </>}
          {record.task==='fit'&&<section className="aiAnswer"><b>智能外壳 · {candidate?'候选':'当前方案'}</b>
            {record.designNotes.map((note:string)=><p key={note}>{note}</p>)}
            <button onClick={()=>setTab('验证')}>查看干涉与公差</button></section>}
          <details><summary>手动调用时发送的资料</summary><p>当前板框、孔位、封装、焊盘、网络、原理图摘要、BOM、DRC 状态、模型尺寸、参数、问题、选中位号、近期对话与所选技能。文本接口不发送原始 STEP、工程文件和图片。</p></details>
          {skills.some((item:any)=>!item.builtin&&item.enabled)&&<details><summary>补充 Skill</summary>{skills.filter((item:any)=>!item.builtin&&item.enabled).map((item:any)=>
            <label key={item.id}><input type="checkbox" checked={extras.includes(item.id)} onChange={()=>setExtras(toggle(extras,item.id))}/>{item.name}</label>)}</details>}
          <textarea rows={2} maxLength={8000} value={text} onChange={event=>setText(event.target.value)} placeholder="降低上盖 3 mm，保留按键中心。选择下方任务发送。"/>
          <div className="aiTasks">{skills.filter((item:any)=>item.builtin).map((item:any)=><button key={item.id} disabled={!!busy||dirty||!config?.configured||!item.enabled||!!record.trial&&item.id!=='analyze'}
            title={item.enabled?item.description:'已在 Skill 中心禁用'} onClick={()=>{send('aiRun',{task:item.id,text,ref:selected,extras});setText('')}}>{tasks[item.id]}</button>)}</div>
          <small>每次点击发送一次任务，自动优化最多 3 轮。</small>
          <details className="aiTools"><summary>当前工程资料</summary>
            <p>{data.bomFile||'未关联 BOM'}　·　{data.bom.length} 行</p>
            <p>{data.paths.pcba||'未指定 PCBA STEP'}　·　{data.capture?'已匹配 EDA 回读':'EDA 回读待更新'}</p>
            {ai.notes.map((note:string)=><p key={note}>{note}</p>)}
            <div className="row">{[['bom','BOM'],['model','STEP'],['capture','回读']].map(([action,name])=><button className="mini" key={action} disabled={!!busy||dirty} onClick={()=>send(action,{role:'pcba'})}>{name}</button>)}</div>
          </details>
          {proposal&&<PcbChoice key={proposal.summary} {...{proposal,send,busy:!!busy}}/>}
          {copy&&<div className="verdict"><b>{copy.summary}</b><p>{copy.path}</p>
            <p>受影响网络　{copy.affectedNets.join('、')}　未接触走线　{copy.disconnected?.join('、')||'未检出或未检查'}</p>
            <p>整板 DRC　{copy.drcStatus}　{copy.newViolations?`新增 ${copy.newViolations.length} 项`:'未对比原板'}</p>
            {copy.report&&<p>副本装配复验　{copy.boardSource} · {copy.report.blocked} 处受阻 · {copy.report.unchecked} 项未检查</p>}
            {copy.notes?.map((note:string)=><p key={note}>{note}</p>)}
            {copy.report?.issues.map((issue:any,index:number)=><p key={index}>{issue.phase} · {issue.moving} / {issue.fixed}　{issue.detail}</p>)}
            {copy.warnings?.map((note:string)=><p key={note}>{note}</p>)}
            {copy.details&&<details><summary>DRC 详情</summary><pre>{JSON.stringify(copy.details,null,2)}</pre></details>}
            {copy.path&&<button disabled={!!busy} onClick={()=>send('open',{path:copy.path})}>打开副本</button>}</div>}
          {[...dialogue].reverse().map((item:any,index:number)=><section className="aiAnswer" key={index}><b>{tasks[item.task]} · {item.mode||'本地'}</b><small>{item.question}</small><p>{item.answer}</p></section>)}
        </>}
        {tab==='试装'&&<TrialPanel {...{ai,send,config,busy,settings,text,setText,edits,selected,dirty,reviewed,before,view,changeView,stage:active,navigate,sameBatch}} setEdits={(next:any)=>{setEdits(next);setClock(-1);setPlaying(false);setCompare(false)}} focus={(label:string)=>pick('mechanical',label)} verify={()=>navigate(5)}/>}
        {tab==='参数'&&(record.trial?<><p>当前查看导入件试装。可在试装页调整角色与位姿，或生成仅含主板的新候选，再修改参数。</p><button disabled={!!busy||dirty} onClick={()=>send('aiBoardOnly')}>生成仅含主板的新候选</button></>:<Editor key={selected+record.id} {...{...ai,selected,send,busy:!!busy||dirty}}/>)}
        {tab==='验证'&&<><h3>{summary}</h3><p>仅验证当前几何与指定直线运动。保留未确认参数，不能据此放行制造。</p>
          {completeness}
          {report?.issues.map((issue:any,index:number)=><button className="aiIssue" key={index} onClick={()=>{setCompare(false);changeView({});setConflict([issue.moving,issue.fixed]);setHidden([]);setClock(-1);setPlaying(false)}}>
            {issue.state==='blocked'?'受阻':'待核实'} · {issue.phase}<br/>{issue.moving} / {issue.fixed}　{issue.detail}
            {issue.center&&<small>首个相交区域中心　{fmt(issue.center)} mm</small>}
            {Object.entries(issue.sources??{}).map(([ref,source])=><small key={ref}>{ref} · {String(source)}</small>)}</button>)}
          {report?.fit&&<><FitReport fit={report.fit} focus={(ref:string)=>{
            const label=/^H\d+$/.test(ref)&&!labels[ref]?'Screw'+ref.slice(1):ref
            setSelected(label);setConflict([label]);setHidden([]);setClock(-1);setPlaying(false)
          }}/>{record.trial?<button className="full" onClick={()=>navigate(6)}>优化配合与装入顺序</button>:smart}</>}
          {report?.alternatives.map((issue:any,index:number)=><p key={index}>备选动作 · {issue.moving} {issue.phase}　{issue.detail}</p>)}
          {report?.steps.length>0&&<><h3>规划顺序</h3>{report.steps.map((step:string,index:number)=><p key={index}>{index+1}. {step}</p>)}</>}
          <h3>待复核依据</h3>{[...new Set<string>([...data.notes,...record.notes])].map(note=><p key={note}>{note}</p>)}
        </>}
        {tab==='历史'&&<><h3>确认与导出</h3><p>{shown?`将导出${version}的完整模型和评审记录，隐藏与剖切不影响文件。`:'先生成候选，或在下方选择历史版本。'}</p>
          {!before&&completeness}
          {candidate&&current&&<button className="full" disabled={!!busy||dirty||!!proposal} onClick={()=>{setPlaying(false);setClock(-1);setCompare(!before)}}>{before?'切换至候选':'切换至当前'}并查看导出目标</button>}
          {mismatch&&<button className="full" disabled={!!busy||dirty} onClick={()=>send('aiRestoreParts')}>载入该版本批次后导出</button>}
          <h3>与父版本对比</h3><p>{record.parent?.slice(0,7)||'工程输入'} → {record.id.slice(0,7)}　{record.model}</p>
          {record.id&&<p>原　{metric(history.find((item:any)=>item.id===record.parent))}<br/>新　{metric(record)}</p>}
          {Object.entries(record.changes??{}).map(([key,delta]:any)=>/^M\d+$/.test(key)?<PoseChange key={key} label={key} delta={delta} focus={(id:string)=>{setCompare(false);setConflict([id]);setHidden([]);changeView({});setSelected(id)}}/>:<p key={key}>{fields[key]||key}　{JSON.stringify(delta.before)} → {JSON.stringify(delta.after)}</p>)}
          {history.map((item:any)=><button className={'aiIssue '+(item.id===record.id?'active':'')} key={item.id} disabled={!!busy||dirty}
            onClick={()=>send('aiChoose',{id:item.id})}>{item.id===current?'当前 · ':''}{item.id.slice(0,7)}　{tasks[item.task]}　{item.date.replace('T',' ')}<br/>{metric(item)}　{item.summary}</button>)}
          {!history.length&&<p>生成模型后，可在这里选择历史版本并恢复。</p>}</>}
      </div>
      {(busy||message)&&<div className="aiStatus" role="status">{busy||message}{busy&&stop&&<button className="mini" onClick={stop}>停止任务</button>}</div>}
      <div className="run"><button disabled={!shown||!!busy||unverified||!!proposal} className="full" onClick={()=>send('aiExport',{id:shown,name:data.name+'-'+version})}><Download/>导出{version} · STEP 评审包</button></div>
    </aside>
    <footer className="row">仅供评审　·　{data.drc===true?'原板 DRC 通过':data.drc===false?'原板 DRC 未通过':'原板 DRC 待核对'}<span className="spacer"/>
      {resources&&<><svg width="74" height="22" role="img" aria-label="引擎最近 40 次内存采样"><polyline stroke="#2172ce" strokeWidth="1.6" fill="none" points={usage.map((value,index)=>`${index*1.85},${21-value*20/Math.max(500,...usage)}`).join(' ')}/></svg>
      <span title="最近一次采样 · 引擎 CPU 占全机比例、进程专用内存、系统可用物理内存">单核 · CPU {resources.cpu}% · {resources.private} MiB · 可用 {(resources.free/1024).toFixed(1)} GiB</span></>}
      <label title="降低预览像素密度并隐藏边线，不改变求解精度"><input type="checkbox" checked={detail} onChange={()=>{localStorage.setItem('lightPreview',detail?'0':'1');setDetail(!detail)}}/>轻量预览</label>
      <span className="spacer"/>当前版本　{current.slice(0,7)||'尚未接受候选'}　·　mm</footer>
  </main>
}
