import React,{useEffect,useState} from 'react'

export default function PartManager({ai,busy,send,edits,setEdits,view,changeView,dirty}:any){
  const {batch,board,roles,record}=ai
  const [checked,setChecked]=useState<string[]>([])
  const [copies,setCopies]=useState(1)
  const [role,setRole]=useState('')
  const [drag,setDrag]=useState(false)
  const key=JSON.stringify(batch.map((item:any)=>[item.instance,item.sha,item.name]))
  useEffect(()=>setChecked([]),[key])
  const ids=batch.map((item:any)=>item.id)
  const single=checked.length===1?checked[0]:''
  const selected=batch.find((item:any)=>item.id===single)
  const itemRole=(item:any)=>{
    const known=record.trial?.batch.find((old:any)=>old.instance===item.instance&&old.sha===item.sha&&old.name===item.name&&JSON.stringify(old.spec)===JSON.stringify(item.spec))
    return edits[item.id]?.role||(known&&record.trial.poses[item.id].role)||item.spec?.role||item.role
  }
  const kind=selected&&itemRole(selected)
  const missing=['screw','spacer'].includes(kind)?board.holes.length-batch.filter((item:any)=>itemRole(item)===kind).length:0
  const blocked=!!busy||dirty
  const mutate=(op:string,count=1)=>send('aiParts',{op,ids:checked,count})
  const changeRole=()=>{
    const next={...edits}
    for(const id of checked){
      next[id]={...next[id],role}
      delete next[id].target
    }
    setEdits(next)
  }
  const hasPose=selected&&record.trial?.batch.some((item:any)=>item.instance===selected.instance&&item.sha===selected.sha)
  return <section className="partManager">
    <button className={'full dropParts'+(drag?' over':'')} disabled={blocked||batch.length>=24}
      onDragOver={event=>{event.preventDefault();setDrag(true)}} onDragLeave={()=>setDrag(false)}
      onDrop={event=>{event.preventDefault();setDrag(false)
        if(!blocked&&event.dataTransfer.files.length)send('aiImportParts',{op:'append',files:Array.from(event.dataTransfer.files)})
      }} onClick={()=>send('aiImportParts',{op:'append'})}>
      ＋ {batch.length?'追加零件':'批量导入 STEP / STP / STL'} · 可拖入文件
    </button>
    {!!batch.length&&<>
      <div className="row">
        <label><input type="checkbox" checked={checked.length===ids.length} onChange={()=>setChecked(checked.length===ids.length?[]:ids)}/> 全选</label>
        <small>已选 {checked.length} / {ids.length}</small><span className="spacer"/>
        <button className="mini" disabled={blocked||!ai.canUndoBatch} onClick={()=>mutate('undo')}>撤销批次</button>
      </div>
      <div className="batchList">
        {batch.map((item:any)=>{
          const count=batch.filter((other:any)=>other.sha===item.sha).length
          return <label key={item.id}>
            <input type="checkbox" checked={checked.includes(item.id)} onChange={()=>setChecked(checked.includes(item.id)?checked.filter(id=>id!==item.id):[...checked,item.id])}/>
            {item.id} · {roles[itemRole(item)]} · {item.name} {count>1&&<small>同模 ×{count}</small>}
          </label>
        })}
      </div>
      <div className="row">
        <button className="mini" disabled={blocked||!single} onClick={()=>send('aiImportParts',{op:'replace',id:single})}>替换</button>
        <button className="mini" disabled={blocked||!checked.length} onClick={()=>mutate('remove')}>移除选中</button>
        <input aria-label="追加份数" type="number" min="1" max={24-batch.length} value={copies} onChange={event=>setCopies(Number(event.target.value))}/>
        <button className="mini" disabled={blocked||!single||!Number.isInteger(copies)||copies<1||copies+batch.length>24} onClick={()=>mutate('copy',copies)}>复制</button>
      </div>
      {missing>0&&<button className="mini" disabled={blocked||missing+batch.length>24} onClick={()=>mutate('copy',missing)}>按 {board.holes.length} 个板孔补齐 · 增加 {missing} 个{roles[kind]}</button>}
      <div className="row">
        <select aria-label="批量角色" value={role} onChange={event=>setRole(event.target.value)}>
          <option value="">批量指定角色</option>
          {Object.keys(roles).map(key=><option value={key} key={key}>{roles[key]}</option>)}
        </select>
        <button className="mini" disabled={busy||!checked.length||!role||checked.some(id=>edits[id]?.locked)} onClick={changeRole}>指定角色</button>
      </div>
      {hasPose&&<div className="row">
        {['隐藏','透明','单显'].map(mode=><button className="mini" key={mode} onClick={()=>changeView({...view,[single]:view[single]===mode?'':mode})}>{view[single]===mode?'取消':''}{mode}</button>)}
        <button className="mini" onClick={()=>changeView({})}>还原</button>
      </div>}
      {dirty&&<small>先应用或撤销配合修改，再管理批次。</small>}
    </>}
    {!batch.length&&ai.canUndoBatch&&<button disabled={blocked} onClick={()=>mutate('undo')}>恢复移除的零件</button>}
  </section>
}
