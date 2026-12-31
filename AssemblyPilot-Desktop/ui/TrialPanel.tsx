import React from 'react'
import PartManager from './PartManager'

const vector=(values:number[])=>values.map(value=>+value.toFixed(3)).join(' × ')

export default function TrialPanel({ai,send,config,busy,settings,text,setText,edits,setEdits,selected,focus,verify,dirty,reviewed,before,view,changeView,stage,navigate,sameBatch}:any){
  const {batch,record,roles,board}=ai
  const trial=record.trial
  const same=sameBatch
  const change=(id:string,key:string,value:any)=>{
    const next={...edits[id]}
    if(value==='')delete next[key]
    else next[key]=value
    if(key==='role')delete next.target
    const result={...edits,[id]:next}
    if(!Object.keys(next).length)delete result[id]
    setEdits(result)
  }
  const run=(remote:boolean,importOnly=false)=>{
    const manual=Object.fromEntries(Object.entries<any>(edits).map(([id,spec])=>[id,spec.offset?{...spec,offset:spec.offset.map(Number)}:spec]))
    send('aiTrial',{remote,manual,text:remote?text:'',single:!remote&&stage===4,importOnly})
  }
  return <section className="trialPanel">
    <div className="row"><b>{['','零件管理','识别零件','设置配合','试组装','','优化装配'][stage]}</b><span className="spacer"/><button className="mini" disabled={!!busy} onClick={settings}>AI 服务</button></div>
    {(stage===1||!batch.length)&&<>
      <p>每个文件作为一个刚体。可关联主板 STEP 或使用推断主板。</p>
      <PartManager {...{ai,busy,send,edits,setEdits,view,changeView,dirty}}/>
      <small>最多 24 件 · 单件 16 MiB · 不同模型合计 48 MiB · mm</small>
      {!!batch.length&&<button disabled={!!busy} onClick={()=>navigate(2)}>核对角色与目标 →</button>}
    </>}
    {batch.some((item:any)=>item.format==='stl')&&<p className="trialWarn">STL 仅用包围盒预览、验证和导出，内部结构未检查。</p>}
    {!batch.length&&<>
      <button className="primary full" disabled={!!busy||!config?.configured} onClick={()=>send('aiImportParts',{remote:true,text})}>选取文件并自动 AI 试装</button>
      <p>{config?.configured?'选完即发送零件名称、特征、板框、孔位、部分位号及干涉反馈，最多两次请求。':'配置 AI 服务后可一键导入并自动试装。普通导入仅在本地处理。'}</p>
    </>}
    {trial&&!same&&<div className="aiAnswer">图中 {trial.batch.length} 件 · 待试装 {batch.length} 件。<button className="mini" disabled={!!busy||dirty} onClick={()=>send('aiRestoreParts')}>载入图中批次</button></div>}
    {!!batch.length&&<>
      {ai.canResume&&<button disabled={!!busy||dirty} onClick={()=>send('aiTrial',{resume:true})}>恢复上次中断的试装 · 本地复验</button>}
      <textarea rows={2} value={text} maxLength={2000} onChange={event=>setText(event.target.value)} placeholder="可选 AI 要求，例如 M02 是 SW1 的键帽"/>
      {stage===2?<><button className="primary" disabled={!!busy||dirty||!config?.configured} onClick={()=>send('aiIdentify',{text})}>仅 AI 识别 · 不移动零件</button>
        <button onClick={()=>navigate(3)}>使用现有角色 → 设置配合</button></>:<>
      {stage===3&&<button onClick={()=>navigate(4)}>保留设置 → 单轮试组装</button>}
      <div className="row"><button className="primary" disabled={!!busy||!config?.configured} onClick={()=>run(true)}>{stage===6?'AI 优化并验证':'AI 识别并试装'}</button>
        <button disabled={!!busy} onClick={()=>run(false)}>{dirty?'应用并验证':stage===6?'本地优化':stage===4?'单轮试装':stage===3?'自动配合并验证':'本地试装'}</button></div></>}
      {stage===2&&dirty&&<button disabled={!!busy} onClick={()=>run(false)}>应用并验证</button>}
      {trial?.hybrid&&<><p>默认先优化导入件，再合并复验。更换壳体或螺钉前可先退出混合模式。</p>
        <button disabled={!!busy} onClick={()=>run(false,true)}>仅试装导入件 · 新候选</button></>}
      <p>{config?.configured?'AI 发送文件名、特征、板框、孔位、接口与控件摘要及反馈，最多两次请求。':'配置 AI 服务后可用 AI 识别。本地试装无需密钥。'}最多试装三轮，需核对最终位姿。</p>
      {same&&<div className="aiAnswer">
        <b>采用第 {trial.chosen} 轮 · {record.model}</b><p>{record.summary}</p>
        {trial.attempts.map((item:any,index:number)=><details key={index}><summary>{item.note||`第 ${item.number} 轮 · ${item.blocked} 受阻 · ${item.unchecked} 待复核`}</summary>
          <p>{item.summary}</p>{item.order?.map((name:string)=><small key={name}>{name}</small>)}</details>)}
        <button disabled={!!busy} onClick={verify}>查看完整性、混合补件与干涉</button>
      </div>}
      <div className="row"><b>配合设置 · {batch.length} 件</b><span className="spacer"/><button disabled={!!busy} className="mini" onClick={()=>setEdits({})}>清除指定</button></div>
      <small>展开后可指定角色、目标或转角，再点试装生效。</small>
      {batch.map((item:any)=>{
        const {id,features}=item
        const pose=same&&trial.poses[id]
        const edit=edits[id]||{}
        const prior=trial?.batch.find((entry:any)=>entry.instance===item.instance&&entry.sha===item.sha&&entry.name===item.name&&JSON.stringify(entry.spec)===JSON.stringify(item.spec))
        const role=edit.role||pose?.role||(prior&&trial.recognized[id]?.role)||item.spec?.role||item.role
        const holes=['base','lid','bracket','screw','spacer'].includes(role)
        const refs=['button','knob','display','bracket'].includes(role)
        const offset=edit.offset??[0,0,0]
        return <details className={'trialPart '+(selected===id?'active':'')} key={id+item.sha} open={selected===id||undefined}>
          <summary>{id} · {roles[role]} · {item.name}{item.format==='stl'?'（包络）':''}{edit.locked?' · 已锁定':''}</summary>
          <p>{vector(features.size)} mm · {features.solids} 实体 · {features.axes.filter((axis:any)=>axis.inner).length} 内圆柱面 · {features.slots} 槽口</p>
          <p>{pose?.reason||item.spec?.reason||item.reason}</p>
          {!pose&&item.spec&&<p>AI 建议 · {item.spec.target||'自动目标'} · {item.spec.yaw??'自动'}°</p>}
          {pose&&<><button className="mini" onClick={()=>focus(id)}>定位到模型</button>
            <p>{pose.mate} · {pose.target||'板框基准'}<br/>平移 XYZ　{vector(pose.translation)} mm<br/>转角 Y/X/Z　{vector(pose.angles)}°</p>
            {pose.warning&&<p className="trialWarn">{pose.warning}</p>}</>}
          {pose&&<button className="mini" disabled={!!busy||dirty||before} onClick={()=>send('aiReviewPart',{id:record.id,label:id,confirmed:!reviewed.includes(id)})}>
            {reviewed.includes(id)?'撤回人工确认':'人工确认位姿'}</button>}
          {pose&&<label><input type="checkbox" disabled={!!busy||(!edit.locked&&dirty)} checked={!!edit.locked}
            onChange={event=>change(id,'locked',event.target.checked?true:'')}/> 锁定已验证位姿</label>}
          <fieldset disabled={!!busy||!!edit.locked}>
            <div className="row"><select aria-label={id+' 角色'} value={edit.role||''} onChange={event=>change(id,'role',event.target.value)}>
              <option value="">自动角色</option>{Object.entries(roles).map(([key,name])=><option key={key} value={key}>{String(name)}</option>)}</select>
              <select aria-label={id+' 目标'} value={edit.target||''} onChange={event=>change(id,'target',event.target.value)}>
                <option value="">自动目标</option>{holes&&board.holes.map((_:any,index:number)=><option key={index}>H{index+1}</option>)}
                {refs&&Object.keys(board.components).filter(ref=>board.components[ref].layer===1&&!/^H\d+$/.test(ref)).map(ref=><option key={ref}>{ref}</option>)}</select></div>
            <div className="row"><select aria-label={id+' 绕 Z 旋转'} value={edit.yaw??''} onChange={event=>change(id,'yaw',event.target.value===''?'':+event.target.value)}>
              <option value="">自动转角</option>{[0,90,180,270].map(angle=><option value={angle} key={angle}>{angle}°</option>)}</select>
              <label><input type="checkbox" checked={!!edit.flip} onChange={event=>change(id,'flip',event.target.checked)}/> 翻面</label></div>
            <small>配合后偏移 XYZ（mm）</small>
            <div className="row">{['X','Y','Z'].map((axis,index)=><input key={axis} aria-label={id+' 偏移 '+axis} type="number" min="-1000" max="1000" step=".1" value={offset[index]}
              onChange={event=>change(id,'offset',offset.map((value:number,dim:number)=>dim===index?event.target.value:value))} onBlur={()=>change(id,'offset',offset.map(Number))}/>)}</div>
          </fieldset>
        </details>
      })}
    </>}
  </section>
}
