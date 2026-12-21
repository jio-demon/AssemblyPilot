import type {Parts} from './Viewer'

type Vector = [number,number,number]
type Step = {id:string,title:string,offset:Vector,duration:number,tool:boolean}
export type Frame = {index:number,step:Step,remaining:number,installed:Set<string>,done:boolean}

export function group(role:string,label:string,screenFirst:boolean) {
  if(role==='pcba'||role==='sleeves')return 'P'
  if(role==='carrier'||role==='tft'&&screenFirst)return 'S'
  if(role==='tft')return 'display'
  if(role==='bolts')return label
  if(role==='cover')return 'lid'
  if(role==='controls')return label==='Knob'?'knob':label==='M7 washer nut'?'nut':'lid'
  return role
}

export function sequence(data:any,result:any,parts:Parts):Step[] {
  const order=result?.recommended
  const trial=result?.trials?.[order]
  if(!['feasible','reorder'].includes(result?.status)||trial?.state!=='clear'||result.tail?.state!=='clear')return []
  const available=new Set(Object.entries(parts).flatMap(([role,items])=>items.map(part=>group(role,part.label,data.screenFirst))))
  if(!data.roles.every((role:string)=>parts[role]?.length))return []
  const steps:Step[]=[]
  for(const move of [...trial.steps,...result.tail.steps]){
    const offset=move.offset_mm
    if(move.state!=='clear'||!Array.isArray(offset)||offset.length!==3||!offset.every(Number.isFinite))return []
    let id=move.action,title=id,duration=2200,tool=false
    const hole=/^(H\d+) (螺钉|工具进退)$/.exec(id)
    if(id==='S')title=data.screenFirst?'沿导轨滑入带屏支架':'沿导轨滑入空支架'
    else if(id==='P')title='从右侧插入主板与隔套'
    else if(hole){
      if(!data.axes[hole[1]])return []
      tool=hole[2]==='工具进退'
      id=tool?'driver:'+hole[1]:hole[1]
      title=tool?`锁紧 ${hole[1]} 并退刀`:`放入 ${hole[1]} 螺钉`
      duration=Math.round((tool?1550:1100)*(hole[1]==='H3'?1.45:1))
    } else if(id.startsWith('屏幕 CN1'))id='display'
    else if(id.startsWith('合盖'))id='lid'
    else if(id.startsWith('M7 垫片'))id='nut'
    else if(id.startsWith('M7 深套筒')){id='socket';tool=true}
    else if(id.endsWith('旋钮帽'))id='knob'
    else return []
    if(!tool&&!available.has(id))return []
    steps.push({id,title,offset:offset as Vector,duration,tool})
  }
  return steps
}

export function frameAt(steps:Step[],time:number):Frame {
  let index=0
  while(index<steps.length-1&&time>=steps[index].duration){
    time-=steps[index].duration
    index++
  }
  const step=steps[index]
  const fraction=Math.min(1,Math.max(0,time/step.duration))
  const progress=step.tool?Math.min(1,fraction/.39,(1-fraction)/.39):Math.min(1,fraction/.82)
  const remaining=1-progress*progress*(3-2*progress)
  return {index,step,remaining,installed:new Set(['base',...steps.slice(0,index).filter(item=>!item.tool).map(item=>item.id)]),done:fraction===1}
}

export function displacement(frame:Frame,id:string):Vector|null {
  if(frame.installed.has(id))return [0,0,0]
  if(id!==frame.step.id)return null
  return frame.step.offset.map(value=>value*frame.remaining) as Vector
}
