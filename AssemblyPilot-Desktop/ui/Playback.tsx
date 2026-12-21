import React,{useEffect,useMemo,useRef,useState} from 'react'
import {Play,Pause,SkipBack,SkipForward,RotateCcw,X,ShieldAlert} from 'lucide-react'
import {frameAt,sequence,Frame,displacement} from './motion'
import type {Parts} from './Viewer'

type Props={data:any,result:any,parts:Parts,stale:boolean,failed:boolean,
  paint:(frame:Frame|null)=>void,active:(playing:boolean)=>void,changeCase:()=>void}

function Diagram({data,frame}:{data:any,frame:Frame}){
  const shapes=[['base',-13,-12,136,90,0,'#bccce0'],['P',0,0,110,66,7,'#16796b'],
    ['S',-6,12,76,44,17,'#5589c9'],[data.screenFirst?'S':'display',11,16,56,35,21,'#153752'],
    ['lid',-13,-12,136,90,28,'#b4c9e4']] as const
  const tool=frame.step.id.split(':')[1]
  const point=tool?data.axes[tool]:data.board.components.ENC1?.xy
  return <svg className="motionMap" viewBox="-45 -150 305 205" aria-label="装配步骤示意图">
    <g transform="matrix(1 .23 .42 -.6 0 0)">
      {shapes.map(([id,left,back,width,height,level,fill],index)=>{
        const shift=displacement(frame,id)
        if(!shift)return null
        const lift=level+shift[2]
        return <rect key={index} x={left+shift[0]-.60*lift} y={back+shift[1]+1.435*lift} width={width} height={height}
          rx="3" fill={fill} fillOpacity={id==='lid'?.7:.95} stroke={frame.step.id===id?'#1b6dff':'#294e7a'} strokeWidth=".7"/>
      })}
    </g>
    {Object.entries(data.axes).map(([id,xy]:any)=>{
      const shift=displacement(frame,id)
      return shift&&<circle key={id} cx={xy[0]+.42*xy[1]} cy={.23*xy[0]-.6*xy[1]-10-shift[2]} r="2.6" fill="#f0a643"/>
    })}
    {point&&frame.step.tool&&<rect x={point[0]+.42*point[1]-2.5} y={.23*point[0]-.6*point[1]-(tool?10:19)-52-100*frame.remaining}
      width="5" height="52" rx="1" fill="#1767da"/>}
    {point&&['nut','knob'].map(id=>{
      const shift=displacement(frame,id)
      return shift&&<circle key={id} cx={point[0]+.42*point[1]} cy={.23*point[0]-.6*point[1]-30-shift[2]} r={id==='nut'?5:9} fill={id==='nut'?'#e9a433':'#1b3555'}/>
    })}
    <text x="95" y="48" textAnchor="middle" fontSize="6" fill="#405a7c">工序示意 · 三维预览不可用</text>
  </svg>
}

export default function Playback({data,result,parts,stale,failed,paint,active,changeCase}:Props){
  const steps=useMemo(()=>sequence(data,result,parts),[data,result,parts])
  const total=steps.reduce((sum,step)=>sum+step.duration,0)
  const [time,setTime]=useState<number|null>(null)
  const [speed,setSpeed]=useState(1)
  const [running,setRunning]=useState(false)
  const callback=useRef({paint,active})
  callback.current={paint,active}
  const started=time!==null&&total>0&&!stale
  const frame=started?frameAt(steps,time):null
  useEffect(()=>{
    if(!running||!started)return
    let previous=performance.now()
    const timer=window.setInterval(()=>{
      const now=performance.now()
      const elapsed=Math.min(120,now-previous)
      previous=now
      if(!document.hidden)setTime(old=>Math.min(total,(old??0)+elapsed*speed))
    },40)
    return ()=>clearInterval(timer)
  },[running,started,total,speed])
  useEffect(()=>{
    if(time===total)setRunning(false)
    if(started)callback.current.paint(frame)
  },[time,started,total])
  useEffect(()=>{
    if(!started)return
    callback.current.active(true)
    return ()=>{callback.current.paint(null);callback.current.active(false)}
  },[started])
  const stop=()=>{setRunning(false);setTime(null)}
  const toggle=()=>{
    if(time===null||time===total){setTime(0);setRunning(true)}
    else setRunning(!running)
  }
  const jump=(index:number)=>{
    setRunning(false)
    setTime(steps.slice(0,Math.max(0,index)).reduce((sum,step)=>sum+step.duration,0))
  }
  if(!frame)return <div className="presentation intro">
    <div><b>{stale?'等待复验':total?`${data.revision} · 方案 ${data.case}`:result.status?.startsWith('infeasible')?'装配受阻':'暂无可播放的装配路径'}</b>
      <small>{total&&!stale?`${steps.length} 个动作 · 约 ${Math.round(total/1000)} 秒`:'请先完成装配复验并载入模型'}</small></div>
    <button className="primary startMotion" disabled={stale||!total} onClick={toggle}><Play/>播放安装流程</button>
    {!total&&!stale&&data.case==='C'&&data.cases.includes('C2')&&<button onClick={changeCase}>切换 C2 复验</button>}
  </div>
  return <>
    {failed&&<Diagram {...{data,frame}}/>}
    <div className="presentation transport">
      <div className="row"><span className="stepIndex">{frame.index+1} / {steps.length}</span>
        <strong>{frame.done?'装配演示完成':frame.step.title}</strong><span className="spacer"/>
        <small>{(time!/1000).toFixed(1)} / {(total/1000).toFixed(1)} 秒</small></div>
      <input aria-label="安装进度" type="range" min="0" max={total} value={time!} step="1"
        onChange={event=>{setRunning(false);setTime(+event.target.value)}}/>
      <div className="row">
        <button title="上一步" disabled={!frame.index} onClick={()=>jump(frame.index-1)}><SkipBack/></button>
        <button className="primary toggleMotion" onClick={toggle}>{running?<><Pause/>暂停</>:frame.done?<><RotateCcw/>重播</>:<><Play/>继续</>}</button>
        <button title="下一步" disabled={frame.done} onClick={()=>jump(frame.index+1)}><SkipForward/></button>
        <select aria-label="播放速度" value={speed} onChange={event=>setSpeed(+event.target.value)}>{[.5,1,1.5,2].map(rate=><option key={rate} value={rate}>{rate}×</option>)}</select>
        <span className="spacer"/><small className="row"><ShieldAlert/>名义路径 · 仅供评审</small>
        <button title="结束播放" onClick={stop}><X/></button>
      </div>
    </div>
  </>
}
