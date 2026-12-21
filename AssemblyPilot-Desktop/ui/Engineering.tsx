import React, {useState} from 'react'
import {Box, Check, ChevronRight, CircleAlert, CircleCheck, Download, FileCheck2, Wrench} from 'lucide-react'

const fields = {
  side:'侧向间隙', top:'顶部间隙', wall:'壁厚', gap:'批杆单侧余量',
  support:'支撑高度', outer:'支撑外径', bore:'隔套内径', length:'螺钉长度', minimum:'最小旋入', depth:'可用牙深'
}

function Dimensions({names,config}:any){
  return <div className="dimGrid">{names.map((name:keyof typeof fields)=>
    <label key={name}>{fields[name]}<input type="number" name={name} min=".001" max="1000" step="any" required defaultValue={config[name]}/></label>)}</div>
}

export function Design({data,send,save,disabled,inspect}:any){
  const plan=data.design
  const {hardware,config}=plan
  const [dirty,setDirty]=useState(false)
  const [kind,setKind]=useState(config.kind)
  const peak=plan.peak
  return <>
    <div className="volume">
      <span className="row"><Box/>主板内腔估算 <span className="spacer"/>mm</span>
      <strong>{plan.inner.join(' × ')}</strong>
      <div>等厚外形　{plan.outer.join(' × ')}</div>
    </div>
    <p>蓝框为内腔，金色为支撑位置。仅计已知顶层器件，另留屏幕、线束、插拔和散热空间。</p>
    {peak && <button className="fileRow row" onClick={()=>inspect(peak)}>最高点 · {peak}　{plan.heights[peak].height} mm<span className="spacer"/>核对高度<ChevronRight/></button>}
    {plan.access && <p>H3 建议孔径 ≥ {plan.access} mm　·　{data.bore?`现有 Ø${data.bore}`:'现有孔待核对'}</p>}
    {plan.advice.map((text:string)=><p key={text}>{text}</p>)}
    {!!plan.warnings.length && <details open={!!plan.unknown.length}><summary>结构提示 · {plan.warnings.length}</summary>
      {plan.warnings.map((text:string)=><p className="problem" key={text}>{text}</p>)}
      {[...plan.unknown,...plan.pending].map((ref:string)=><button key={ref} className="mini chip" onClick={()=>inspect(ref)}>{ref}　{plan.heights[ref]?.height??'待补'}</button>)}
    </details>}
    <form onChange={()=>setDirty(true)} onSubmit={event=>{
      event.preventDefault()
      const values=Object.fromEntries(new FormData(event.currentTarget))
      send('design',{snapshot:data.snapshot,values:{...values,thread:Number(values.thread)}})
    }}>
      <details><summary>内腔与工具余量 · mm</summary>
        <Dimensions names={['side','top','wall','gap']} config={config}/>
      </details>
      <h3 className="row"><Wrench/>主板标准件选型</h3>
      {hardware.items.map((item:any)=><div className="hardware" key={item.name}>
        <div className="row"><b>{item.name}</b><span className="spacer"/>{item.qty} 件</div>
        <small>{item.spec} mm　{item.code||'订货号待查'}</small></div>)}
      <p>最小单侧间隙 {hardware.clearance??'—'} mm<br/>夹持厚度 {hardware.grip} mm　·　旋入 {hardware.engagement} mm</p>
      {hardware.warnings.map((text:string)=><p className="problem" key={text}>{text}</p>)}
      <small>仅按牙深筛选的长度　{hardware.candidates.join(' / ')||'无'} mm</small>
      <details><summary>调整紧固方案 · mm</summary>
        <div className="dimGrid"><label>支撑方式<select name="kind" value={kind} onChange={event=>setKind(event.target.value)}>
          <option value="sleeve">绝缘隔套</option><option value="post">内螺纹铜柱</option></select></label>
          <label>螺纹<select name="thread" defaultValue={config.thread}>{[2,2.5,3,4].map(value=><option key={value} value={value}>M{value}</option>)}</select></label></div>
        <Dimensions names={['support','outer','length','minimum','depth',...(kind==='post'?[]:['bore'])]} config={config}/>
        <small>{kind==='post'?'螺钉穿板后旋入铜柱，另核固定端与电气绝缘。':'螺钉穿板和隔套后旋入底座，另核隔套内径。'}旋入上下限为设计假设，请按材料与实测值修改。</small>
      </details>
      <details><summary>本地选型表 · {data.catalog.items.length} 项候选</summary>
        <p>{data.catalog.message}</p>
        <small>将核对过的规格填入工程目录 Manufacturing/FA/catalog.csv。按已应用参数筛选，点击候选填入表单，再核对并应用。</small>
        {data.catalog.items.map((item:any,index:number)=><div className="hardware" key={index}>
          <b>{item.description} mm</b><small>{item.code} · {item.source}</small>
          <button className="mini" type="button" disabled={dirty} onClick={event=>{
            const form=event.currentTarget.form!
            const screw=item.category==='螺钉'
            form.querySelector<HTMLInputElement>(screw?'[name=screwCode]':'[name=supportCode]')!.value=item.code
            if(screw)form.querySelector<HTMLInputElement>('[name=length]')!.value=item.length
            const source=form.querySelector<HTMLInputElement>('[name=source]')!
            source.value=[...new Set([source.value,item.source].filter(Boolean))].join(' / ')
            setDirty(true)
          }}>填入候选</button>
        </div>)}
      </details>
      <details><summary>订货号与选型依据</summary>
        <p>优先通过嘉立创下单助手核对立创商城现货，记录 C 编码或 FA 货号。</p>
        {Object.entries({screwCode:'螺钉订货号',supportCode:'支撑件订货号',source:'规格书、实测记录或复核依据'}).map(([name,label])=>
          <label key={name}>{label}<input name={name} maxLength={200} defaultValue={config[name]}/></label>)}
      </details>
      <p><small>参数仅用于设计推算。变更方案后请同步修改实际模型并复验。</small></p>
      <button type="submit" className="primary full" disabled={disabled||!dirty}><Check/>{dirty?'应用参数并重算':'当前参数已应用'}</button>
    </form>
    <button className="full" disabled={disabled||dirty} onClick={()=>save('reference')}><Download/>结构参考 · DXF / STEP / CSV</button>
  </>
}

export function Manufacturing({data,send,save,disabled}:any){
  const groups=['PCB','SMT','LCSC','FA','CAD'].map(key=>[key,data.packages[key]])
  const count=groups.filter(([,group]:any)=>group.approved).length
  return <>
    <div className="row"><h3>制造资料</h3><span className="spacer"/><small>{count} / 5 已验证</small></div>
    <div className="progress">{groups.map(([key,group]:any)=><i key={key} className={group.approved?'pass':group.issues.length?'':'pending'}/>)}</div>
    <p>展开查看文件和阻断原因。分项需同版资料齐全，并有独立验证记录。</p>
    {groups.map(([key,group]:any)=><details className="channel" key={key}>
      <summary><span className="row">{group.approved?<CircleCheck/>:group.issues.length?<CircleAlert/>:<FileCheck2/>}
        <b>{group.title}</b><span className="spacer"/><small>{group.stale?'已失效':group.approved?'可导出':group.issues.length?`待处理 ${group.issues.length}`:'待验证'}</small><ChevronRight/></span></summary>
      <p>{group.instruction}</p>
      {group.files.map((file:any)=><div key={file.path} className="sourceFile" title={file.path}>{file.name}<small>{file.sha256.slice(0,14)}</small></div>)}
      {key==='FA' && <p>按结构面板自动生成主板螺钉、支撑件明细。</p>}
      {group.issues.map((text:string)=><p className="problem" key={text}>{text}</p>)}
      {!group.issues.length && !group.approved && <form onSubmit={event=>{
        event.preventDefault()
        const source=new FormData(event.currentTarget).get('source')
        if(confirm(`已核实 ${group.title} 的版本、内容及工艺，确认分项放行？`))
          send('approve',{snapshot:data.snapshot,channel:key,digest:group.digest,source})
      }}><label>同版验证记录或单号<input name="source" required maxLength={200}/></label><button className="full" disabled={disabled}>确认已通过验证</button></form>}
      {group.approved && <><p>{group.evidence.source} · {group.evidence.date}</p>
        <button className="full primary" disabled={disabled} onClick={()=>save(key)}><Download/>导出分项制造包</button>
        <button className="mini" disabled={disabled} onClick={()=>send('approve',{snapshot:data.snapshot,channel:key,revoke:true})}>撤回确认</button></>}
    </details>)}
    <details><summary>如何补充资料</summary>
      <p>在工程根目录 Manufacturing 下放入以下文件，保存后自动核对。</p>
      <p>PCB / 一份正式 CAM ZIP<br/>SMT / 贴片 BOM 和坐标 CSV<br/>CAD / 独立 STEP 或二进制 STL</p>
      <p>商城使用「资料」关联的物料表。FA 使用「结构」中记录的订货号与依据。</p>
    </details>
    <button className="primary full" disabled={disabled} onClick={()=>save('checklist')}><Download/>五类评审清单</button>
    <button className="full" disabled={disabled||!data.whole} onClick={()=>save('all')}><Download/>整机制造包</button>
    <small>评审清单仅含核对表、文件索引与尺寸。整机制造需五类验证和整机放行。</small>
  </>
}
