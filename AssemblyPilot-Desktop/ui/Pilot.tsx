import React,{useEffect,useState} from 'react'
import {Box,Check,Download,Eye,EyeOff,Lock,LockOpen,Pause,Play,Settings2,Sparkles,X} from 'lucide-react'
import Viewer from './Viewer'
import './pilot.css'

const tasks:Record<string,string>={analyze:'分析工程',parts:'补齐缺件',board:'生成主板',shell:'生成壳体',assembly:'生成整机',verify:'规划与验证',optimize:'自动优化',pcb:'PCB 建议',manual:'本地修改'}
const roles:Record<string,string>={board:'主板组件',base:'底壳',supports:'隔柱',fasteners:'紧固件',brackets:'支架',lid:'上盖与控件',knobs:'旋钮',nuts:'螺母'}
const fields:Record<string,string>={wall:'壁厚',side:'侧隙',top:'顶隙',stand:'隔柱高',radius:'圆角',screw:'螺钉直径',driver:'批杆直径',vents:'散热孔数',openings:'开孔',sizes:'器件尺寸',order:'装配顺序',nuts:'螺母',washers:'垫片',mount:'底部安装孔',brackets:'支架',confirmed:'确认记录',sources:'尺寸来源',full:'整机'}
const fmt=(values:number[])=>values.map(value=>Number(value.toFixed(3))).join(' × ')
const toggle=(items:string[],key:string)=>items.includes(key)?items.filter(item=>item!==key):[...items,key]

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
    <p>密钥由 Windows 当前账户保护。测试仅使用已保存配置，发送一条不含工程的请求，可能产生费用。</p>
    <div className="row"><button disabled={busy} className="primary">保存设置</button>
      <button type="button" disabled={busy||!config.configured} onClick={()=>send('aiTest')}>测试连接</button>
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

function Editor({record,board,selected,send,limits,locks,busy}:any){
  const params=record.params
  const ref=selected
  const item=board.components[ref]
  const evidence=record.evidence[ref]
  const lock=(key:string)=><button type="button" className="bare" title={locks.includes(key)?'解除锁定':'锁定参数'}
    onClick={()=>send('aiLock',{locks:toggle(locks,key)})}>{locks.includes(key)?<Lock/>:<LockOpen/>}</button>
  const [invalid,setInvalid]=useState('')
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
      for(const key of ['nuts','washers','mount'])if(!locks.includes(key))patch[key]=values.has(key)
      try{
        for(const key of ['openings','brackets','order'])if(!locks.includes(key)){
          patch[key]=JSON.parse(String(values.get(key)))
          if(key==='openings')for(const id of Object.keys(params.openings))if(!(id in patch[key]))patch[key][id]=null
        }
        setInvalid('')
        send('aiManual',{patch,full:true})
      }catch{setInvalid('请检查开孔、支架和装配顺序的 JSON 格式')}
    }}>
      {Object.keys(limits).map(key=><div className="row aiField" key={key}><label htmlFor={'ai-'+key}>{fields[key]}</label>
        <input type="number" id={'ai-'+key} name={key} min={limits[key][0]} max={limits[key][1]} step={key==='vents'?1:'any'} required disabled={locks.includes(key)} defaultValue={params[key]}/>{lock(key)}</div>)}
      {['nuts','washers','mount'].map(key=><div className="row" key={key}><label><input name={key} type="checkbox" disabled={locks.includes(key)} defaultChecked={params[key]}/> {fields[key]}</label>{lock(key)}</div>)}
      {['openings','brackets','order'].map(key=><details key={key}><summary>{fields[key]} · JSON</summary>
        <div className="row">{lock(key)}{locks.includes(key)?'已锁定':'可编辑'}</div>
        <textarea rows={6} name={key} disabled={locks.includes(key)} defaultValue={JSON.stringify(params[key],null,2)}/></details>)}
      {invalid&&<p className="problem">{invalid}</p>}
      <button className="primary full">生成整机候选并验证</button>
    </form>
  </fieldset>
}

export default function Pilot({state,ai,models,parts,send,config,skills,busy,settings,message,stop,baseline}:any){
  const {record,board,candidate,current,history,proposal,copy,dialogue}=ai
  const [tab,setTab]=useState('助手')
  const [selected,setSelected]=useState(Object.keys(board.components)[0]||'')
  const [filter,setFilter]=useState('')
  const [hidden,setHidden]=useState<string[]>([])
  const [conflict,setConflict]=useState<string[]>([])
  const [expanded,setExpanded]=useState(false)
  const [text,setText]=useState('')
  const [extras,setExtras]=useState<string[]>([])
  const [clock,setClock]=useState(-1)
  const [playing,setPlaying]=useState(false)
  const [compare,setCompare]=useState(false)
  const before=compare&&!!candidate&&!proposal&&!!baseline.board
  const report=record.report
  const motions:any[]=report?.motions??[]
  const duration=motions.reduce((total,step)=>total+step.duration,0)
  useEffect(()=>{setClock(-1);setPlaying(false);setConflict([]);setHidden([]);setExpanded(false);setCompare(false)},[record.id,proposal?.summary,candidate])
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
  const pilot:any={conflict,review:record.evidence,proposal,stand:record.id?record.params.stand:0}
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
      }else pilot.shifts[step.id]=(1-progress)*step.offset[2]
      elapsed-=step.duration
    }
  }
  const bounds={...state.data.bounds}
  if(!before)for(const [ref,entry] of Object.entries<any>(record.evidence)){
    const xy=board.components[ref].xy
    bounds[ref]=[-1,1].map(sign=>xy.map((value:number,axis:number)=>value+sign*entry.size[axis]/2))
  }
  const data={...state.data,board,bounds,pilot:before?{conflict:[],review:{}}:pilot,key:before?current:record.id||state.data.key,axes:{}}
  const visibleParts=before?baseline:record.id?models:parts.pcba?{pcba:parts.pcba}:{}
  const pick=(role:string,label:string)=>{
    setSelected(label);setHidden(toggleOff=>toggleOff.filter(key=>key!==role))
    if(board.components[label])setTab('参数')
  }
  const selectedRole=report?.byLabel[selected]??'pcba'
  const pending=Object.values(record.evidence).filter((item:any)=>item.review).length
  const labels:Record<string,string>=report?.byLabel??Object.fromEntries(Object.keys(board.components).map(ref=>[ref,'board']))
  const query=filter.trim().toLowerCase()
  const matches=Object.keys(labels).filter(label=>{
    const item=board.components[label]
    return !query||[label,item?.footprint,item?.device,item?.material.sku].some(value=>value?.toLowerCase().includes(query))
  })
  const summary=report?`${report.blocked} 处受阻 · ${report.unchecked} 项未检查 · ${pending} 件待确认`:'导入完成 · 尚未生成候选'
  return <main className="work aiDesk">
    <section className="tree"><div className="sectionTitle row"><Box/><b>装配结构</b></div>
      <div className="aiSearch"><input type="search" value={filter} onChange={event=>setFilter(event.target.value)}
        aria-label="搜索装配结构" placeholder="查位号、封装或料号"/></div>
      <div className="components">
        {!matches.length&&<p className="muted">未找到匹配的零件</p>}
        {Object.keys(roles).filter(role=>matches.some(label=>labels[label]===role)).map(role=><section key={role}>
          <div className="row aiGroup">{roles[role]}<span className="spacer"/>
            <button className="bare" title="显示或隐藏" onClick={()=>setHidden(toggle(hidden,record.id?role:'pcba'))}>{hidden.includes(record.id?role:'pcba')?<EyeOff/>:<Eye/>}</button></div>
          {matches.filter(label=>labels[label]===role).map(label=><button key={label} className={'aiPart '+(selected===label?'active':'')} onClick={()=>pick(record.id?role:'pcba',label)}>
            {label}<span className="spacer"/>{record.evidence[label]?.review&&<small>待确认</small>}</button>)}
        </section>)}
      </div>
      <div className="treeFoot"><b>{board.name}　{fmt(board.size)} mm</b><p>{board.holes.length} 安装孔 · {data.bom.length} 行 BOM</p>
        <div className="row">{[['bom','BOM'],['model','主板 STEP'],['capture','回读']].map(([action,name])=><button className="mini" key={action} disabled={!!busy} onClick={()=>send(action,{role:'pcba'})}>{name}</button>)}</div></div>
    </section>
    <section className="stage">
      <Viewer {...{data,parts:visibleParts,selected:selectedRole+':'+selected,hidden,exploded:expanded,onPick:pick}}
        key={record.id||'source'} designMode={false} present={false} result={state.result} stale={false} changeCase={()=>{}} focus={0} hit={null} blocked={false} onFocus={()=>{}}
        onReset={()=>{setExpanded(false);setHidden([]);setConflict([])}} onExpand={()=>setExpanded(!expanded)}/>
      <div className="aiCaption"><b>{proposal?'PCB 差异预览':before?'对照 · 当前方案':candidate?'候选方案':record.id?'当前方案':'工程输入'}　{(before?current:record.id).slice(0,7)}</b>
        <small>{proposal?'蓝色板框 · 橙色为目标位置':before?'对照视图，右栏数据属于候选':summary}</small>
        {candidate&&!proposal&&baseline.board&&<button className="mini" disabled={!!busy} onClick={()=>{setClock(-1);setPlaying(false);setCompare(!before)}}>{before?'查看候选':'对照当前方案'}</button>}
        {duration>0&&!proposal&&!before&&<div className="row"><button className="mini" onClick={()=>{if(clock===duration)setClock(0);setPlaying(!playing)}}>{playing?<Pause/>:<Play/>}{playing?'暂停':'回放'}</button>
          {clock>=0&&<><input type="range" aria-label="装配进度" value={clock} min={0} max={duration} onChange={event=>{setPlaying(false);setClock(+event.target.value)}}/>
            <button className="bare" title="结束回放" onClick={()=>{setPlaying(false);setClock(-1)}}><X/></button></>}</div>}
        {title&&<small>{title}</small>}
      </div>
    </section>
    <aside>
      <nav className="tabs row">{['助手','参数','验证','历史'].map(name=><button key={name} className={tab===name?'active':''} onClick={()=>setTab(name)}>{name}</button>)}</nav>
      {candidate&&<div className="aiAccept"><div className="row"><b>候选 {candidate.slice(0,7)}</b><span className="spacer"/>
        <button disabled={!!busy} className="mini" onClick={()=>send('aiChoose',{id:''})}>拒绝</button>
        <button disabled={!!busy} className="primary mini" onClick={()=>send('aiAccept')}><Check/>接受</button></div>
        <small>{Object.keys(record.changes).map(key=>fields[key]||key).join('、')||'生成模型'} · 仅供评审</small></div>}
      <div className="pane" key={tab}>
        {tab==='助手'&&<>
          <div className="row"><Sparkles/><b>AI 装配助手</b><span className="spacer"/><button className="mini" onClick={settings}><Settings2/>AI 服务</button></div>
          <p className="aiIntro">{config?.configured?config.model+' · '+config.address:'未配置服务，可先在本地生成模型。'}</p>
          <div className="aiTasks"><button disabled={!!busy} onClick={()=>send('aiManual',{patch:{},full:false})}>本地主板</button>
            <button disabled={!!busy} onClick={()=>send('aiManual',{patch:{},full:true})}>本地整机</button></div>
          <details><summary>手动调用时发送的资料</summary><p>当前板框、孔位、封装、焊盘、网络、原理图摘要、BOM、DRC 状态、模型尺寸、参数、问题、选中位号、近期对话与所选技能。文本接口不发送原始 STEP、工程文件和图片。</p></details>
          {skills.some((item:any)=>!item.builtin&&item.enabled)&&<details><summary>补充 Skill</summary>{skills.filter((item:any)=>!item.builtin&&item.enabled).map((item:any)=>
            <label key={item.id}><input type="checkbox" checked={extras.includes(item.id)} onChange={()=>setExtras(toggle(extras,item.id))}/>{item.name}</label>)}</details>}
          <textarea rows={2} maxLength={8000} value={text} onChange={event=>setText(event.target.value)} placeholder="降低上盖 3 mm，保留按键中心。选择下方任务发送。"/>
          <div className="aiTasks">{skills.filter((item:any)=>item.builtin).map((item:any)=><button key={item.id} disabled={!!busy||!config?.configured||!item.enabled}
            title={item.enabled?item.description:'已在 Skill 中心禁用'} onClick={()=>{send('aiRun',{task:item.id,text,ref:selected,extras});setText('')}}>{tasks[item.id]}</button>)}</div>
          <small>每次点击发送一次任务，自动优化最多 3 轮。</small>
          <details className="aiTools"><summary>当前工程资料</summary>
            <p>{data.bomFile||'未关联 BOM'}　·　{data.bom.length} 行</p>
            <p>{data.paths.pcba||'未指定 PCBA STEP'}　·　{data.capture?'已匹配 EDA 回读':'EDA 回读待更新'}</p>
            {ai.notes.map((note:string)=><p key={note}>{note}</p>)}
            <div className="row">{[['bom','BOM'],['model','STEP'],['capture','回读']].map(([action,name])=><button className="mini" key={action} disabled={!!busy} onClick={()=>send(action,{role:'pcba'})}>{name}</button>)}</div>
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
        {tab==='参数'&&<Editor key={selected+record.id} {...{...ai,selected,send,busy:!!busy}}/>}
        {tab==='验证'&&<><h3>{summary}</h3><p>仅验证当前几何与指定直线运动。保留未确认参数，不能据此放行制造。</p>
          {report?.issues.map((issue:any,index:number)=><button className="aiIssue" key={index} onClick={()=>{setConflict([issue.moving,issue.fixed]);setHidden([]);setClock(-1);setPlaying(false)}}>
            {issue.state==='blocked'?'受阻':'待核实'} · {issue.phase}<br/>{issue.moving} / {issue.fixed}　{issue.detail}</button>)}
          {report?.alternatives.map((issue:any,index:number)=><p key={index}>备选动作 · {issue.moving} {issue.phase}　{issue.detail}</p>)}
          {report?.steps.length>0&&<><h3>规划顺序</h3>{report.steps.map((step:string,index:number)=><p key={index}>{index+1}. {step}</p>)}</>}
          <h3>待复核依据</h3>{[...new Set<string>([...data.notes,...record.notes])].map(note=><p key={note}>{note}</p>)}
        </>}
        {tab==='历史'&&<><h3>与父版本对比</h3><p>{record.parent?.slice(0,7)||'工程输入'} → {record.id.slice(0,7)}　{record.model}</p>
          {Object.entries(record.changes??{}).map(([key,delta]:any)=><p key={key}>{fields[key]||key}　{JSON.stringify(delta.before)} → {JSON.stringify(delta.after)}</p>)}
          {history.map((item:any)=><button className={'aiIssue '+(item.id===record.id?'active':'')} key={item.id} disabled={!!busy}
            onClick={()=>send('aiChoose',{id:item.id})}>{item.id===current?'当前 · ':''}{item.id.slice(0,7)}　{tasks[item.task]}　{item.date.replace('T',' ')}<br/>{item.blocked} 受阻 · {item.unchecked} 未检查　{item.summary}</button>)}
          {!history.length&&<p>生成模型后，可在这里选择历史版本并恢复。</p>}</>}
      </div>
      {(busy||message)&&<div className="aiStatus" role="status">{busy||message}{busy&&stop&&<button className="mini" onClick={stop}>停止任务</button>}</div>}
      <div className="run"><button disabled={!record.id||!!busy} className="full" onClick={()=>send('aiExport',{name:data.name+'-AI'})}><Download/>导出分件与整机 STEP 评审包</button></div>
    </aside>
    <footer className="row">仅供评审　·　{data.drc===true?'原板 DRC 通过':data.drc===false?'原板 DRC 未通过':'原板 DRC 待核对'}<span className="spacer"/>当前版本　{current.slice(0,7)||'尚未接受候选'}　·　mm</footer>
  </main>
}
