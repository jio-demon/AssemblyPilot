import React, {useEffect, useRef, useState} from 'react'
import * as THREE from 'three'
import {OrbitControls} from 'three/addons/controls/OrbitControls.js'
import {Box, Scan, RotateCcw, Plus, Minus, Focus, Layers} from 'lucide-react'
import Playback from './Playback'
import {Frame,group,displacement} from './motion'

export type MeshData = {positions:string,triangles:string,label:string}
export type Parts = Record<string, MeshData[]>
const colors:Record<string,number> = {
  mechanical:0x95b5ce,supports:0xe0a749,fasteners:0x8798ac,brackets:0x4478bd,lid:0xd3e2f5,knobs:0x263953,nuts:0xe0a749,
  base:0xb8c7d9, sleeves:0xe0a749, bolts:0x8798ac, tft:0x173346, cover:0xe0e7f0,
  controls:0x334258, carrier:0x4478bd, tool:0x268fff
}

function surface(role:string, label:string) {
  if(role==='lid'&&label.startsWith('key_'))return 0xf28b32
  if(role==='fasteners'&&label.startsWith('Screw'))return 0x394961
  if (role==='pcba'||role==='board') {
    if (label.startsWith('PCB_')) return 0x197967
    if (label === 'ENC1') return 0xc5ced6
    if (/^R\d/.test(label)) return 0x9bb7d4
    if (/^C\d/.test(label)) return 0xd4a163
    return 0x27354b
  }
  if (label.includes('glass')) return 0x28506a
  return colors[role] ?? 0x8a9aab
}

function decode(value:string) {
  const bytes=atob(value)
  const data=new Uint8Array(bytes.length)
  for(let index=0;index<bytes.length;index++)data[index]=bytes.charCodeAt(index)
  return data.buffer
}

function dispose(group:THREE.Object3D) {
  group.traverse(node=>{
    if (node instanceof THREE.Mesh || node instanceof THREE.Line) {
      node.geometry.dispose()
      node.material.dispose()
    }
  })
  group.clear()
}

function boardGeometry(board:any) {
  const radius=board.cornerRadius
  const outline=new THREE.Shape(radius?undefined:board.outline.map(([left,back]:number[])=>new THREE.Vector2(left,back)))
  if(radius){
    const [[left,top],,[right,bottom]]=board.outline
    outline.moveTo(left+radius,bottom)
    outline.absarc(right-radius,bottom+radius,radius,-Math.PI/2,0,false)
    outline.absarc(right-radius,top-radius,radius,0,Math.PI/2,false)
    outline.absarc(left+radius,top-radius,radius,Math.PI/2,Math.PI,false)
    outline.absarc(left+radius,bottom+radius,radius,Math.PI,Math.PI*1.5,false)
    outline.closePath()
  }
  for (const hole of board.holes) {
    const circle=new THREE.Path()
    circle.absarc(hole.xy[0],hole.xy[1],hole.diameter/2,0,Math.PI*2,false)
    outline.holes.push(circle)
  }
  return new THREE.ExtrudeGeometry(outline,{depth:board.thickness,bevelEnabled:false})
}

function addDesignGuide(guide:THREE.Group, plan:any, axis?:number[]) {
  const [left,back,right,front]=plan.cavity
  const [width,length,height]=plan.inner
  const box=new THREE.BoxGeometry(width,length,height)
  const outline=new THREE.LineSegments(new THREE.EdgesGeometry(box),
    new THREE.LineBasicMaterial({color:0x1264ee,transparent:true,opacity:.8,depthTest:false,depthWrite:false}))
  box.dispose()
  outline.position.set((left+right)/2,(back+front)/2,height/2)
  outline.renderOrder=4
  guide.add(outline)
  if(axis && plan.access) {
    const radius=plan.access/2
    const ring=new THREE.Mesh(new THREE.RingGeometry(radius-.16,radius+.16,64),
      new THREE.MeshBasicMaterial({color:0xf49012,side:THREE.DoubleSide,transparent:true,depthTest:false,depthWrite:false}))
    ring.position.set(axis[0],axis[1],height)
    ring.renderOrder=5
    guide.add(ring)
  }
  const supportHeight=plan.config.support
  for(const hole of plan.holes) {
    const radius=plan.config.outer/2
    const support=new THREE.Mesh(new THREE.CylinderGeometry(radius,radius,supportHeight,32),
      new THREE.MeshBasicMaterial({color:hole.edge<0?0xef4933:0xffac12,transparent:true,opacity:.55,depthTest:false,depthWrite:false}))
    support.rotation.x=Math.PI/2
    support.position.set(hole.xy[0],hole.xy[1],supportHeight/2)
    support.renderOrder=3
    guide.add(support)
  }
  if(plan.peak) {
    const [peakX,peakY]=plan.heights[plan.peak].xy
    const line=new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(peakX,peakY,height-plan.config.top),new THREE.Vector3(peakX,peakY,height)])
    const mark=new THREE.Line(line,new THREE.LineBasicMaterial({color:0x095add,depthTest:false,transparent:true}))
    mark.renderOrder=5
    guide.add(mark)
  }
}

function createScene(host:HTMLDivElement, marker:HTMLButtonElement, select:(role:string,label:string)=>void) {
  const renderer=new THREE.WebGLRenderer({antialias:true,alpha:true,powerPreference:'low-power'})
  renderer.setPixelRatio(Math.min(1.5,devicePixelRatio))
  host.appendChild(renderer.domElement)
  const scene=new THREE.Scene()
  const camera=new THREE.OrthographicCamera(-100,100,100,-100,.1,6000)
  camera.up.set(0,0,1)
  const controls=new OrbitControls(camera,renderer.domElement)
  controls.minZoom=.1
  controls.maxZoom=24
  const rig=new THREE.Group()
  const guide=new THREE.Group()
  scene.add(rig,guide,new THREE.HemisphereLight(0xffffff,0xc9dcf8,1.72))
  const key=new THREE.DirectionalLight(0xfffbf2,2.12)
  key.position.set(-55,-60,120)
  const rim=new THREE.DirectionalLight(0xd3e7ff,1)
  rim.position.set(50,90,40)
  scene.add(key,rim)
  let target=new THREE.Vector3()
  let anchor:THREE.Vector3|null=null
  let interference:THREE.Vector3|null=null
  let width=180
  let frame=0
  let initial=true
  let lastKey=''
  let previousBoard:MeshData[]|undefined
  let lost=false
  let playback=false
  let lastTool=''
  const savedCamera={position:new THREE.Vector3(),target:new THREE.Vector3(),zoom:1}
  const draw=()=>{
    if (frame || lost) return
    frame=requestAnimationFrame(()=>{
      frame=0
      renderer.render(scene,camera)
      if(anchor) {
        const point=anchor.clone().project(camera)
        marker.style.left=`${50+point.x*50}%`
        marker.style.top=`${50-point.y*50}%`
        marker.hidden=Math.abs(point.x)>.9 || Math.abs(point.y)>.88
      } else marker.hidden=true
    })
  }
  const resize=()=>{
    const wide=host.clientWidth, high=host.clientHeight
    if(!wide || !high) return
    const aspect=wide/high
    const extent=Math.max(width/2,width*.39*aspect)
    Object.assign(camera,{left:-extent,right:extent,top:extent/aspect,bottom:-extent/aspect})
    camera.updateProjectionMatrix()
    renderer.setSize(wide,high)
    draw()
  }
  const observer=new ResizeObserver(resize)
  observer.observe(host)
  controls.addEventListener('change',draw)
  const pose=(mode:string)=>{
    if(mode==='in' || mode==='out') camera.zoom=THREE.MathUtils.clamp(camera.zoom*(mode==='in'?1.3:1/1.3),.1,24)
    else {
      const local=mode==='hit'?interference:mode==='H3'?anchor:null
      controls.target.copy(local || target)
      camera.position.copy(controls.target).add(mode==='top'?new THREE.Vector3(0,-.01,720):
        local?new THREE.Vector3(-195,-310,680):new THREE.Vector3(307,-550,535))
      camera.zoom=local?(mode==='hit'?1.6:3.15):1
    }
    controls.update()
    resize()
  }
  let down=new THREE.Vector2()
  renderer.domElement.onpointerdown=event=>{down.set(event.clientX,event.clientY)}
  renderer.domElement.onpointerup=event=>{
    if(playback || event.button || down.distanceTo(new THREE.Vector2(event.clientX,event.clientY))>4) return
    const bounds=host.getBoundingClientRect()
    const pointer=new THREE.Vector2((event.clientX-bounds.left)/bounds.width*2-1,1-(event.clientY-bounds.top)/bounds.height*2)
    const ray=new THREE.Raycaster()
    ray.setFromCamera(pointer,camera)
    const hit=ray.intersectObjects(rig.children.filter(part=>part.visible),false)
      .find(entry=>renderer.clippingPlanes.every(plane=>plane.distanceToPoint(entry.point)>=0))?.object
    if(hit) select(hit.userData.role,hit.name)
  }
  const update=(props:ViewerProps)=>{
    if(playback)return
    const {data,parts,selected,hidden,exploded,focus}=props
    const values=Object.entries(parts)
    const lightweight=!!data.pilot?.detail
    const identifier=JSON.stringify([data.key,values.map(([role])=>role),lightweight])
    if (identifier!==lastKey) {
      const modeChanged=lastKey&&JSON.parse(lastKey)[2]!==lightweight
      renderer.setPixelRatio(lightweight?1:Math.min(1.5,devicePixelRatio))
      lastKey=identifier
      const reuseBoard=!modeChanged&&!!parts.board&&parts.board===previousBoard
      const retained=reuseBoard?rig.children.filter(part=>part.userData.role==='board'):[]
      for(const part of retained)rig.remove(part)
      dispose(rig)
      for(const part of retained)rig.add(part)
      previousBoard=parts.board
      function add(role:string,label:string,geometry:THREE.BufferGeometry) {
        geometry.computeVertexNormals()
        const material=new THREE.MeshStandardMaterial({roughness:.69,metalness:role==='bolts'?.42:.1,side:THREE.DoubleSide})
        const part=new THREE.Mesh(geometry, material)
        part.name=label
        part.userData={role}
        if(!lightweight){
          const edges=new THREE.LineSegments(new THREE.EdgesGeometry(geometry,34),
            new THREE.LineBasicMaterial({color:0x112439,transparent:true,opacity:.30}))
          part.add(edges)
        }
        rig.add(part)
      }
      if (!parts.pcba&&!parts.board) add("pcba","PCB_"+data.name,boardGeometry(data.board))
      for (const [role,items] of values) for (const part of items) {
        if(reuseBoard&&role==='board')continue
        const geom=new THREE.BufferGeometry()
        geom.setAttribute("position",new THREE.BufferAttribute(new Float32Array(decode(part.positions)),3))
        geom.setIndex(new THREE.BufferAttribute(new Uint32Array(decode(part.triangles)),1))
        add(role,part.label,geom)
      }
      const bounds=new THREE.Box3().setFromObject(rig)
      bounds.getCenter(target)
      const size=bounds.getSize(new THREE.Vector3())
      target.z=Math.min(target.z,12)
      width=Math.max(30,Math.max(size.x,size.y,data.pilot?size.z:0)*1.53)
      if (initial) {pose('iso');initial=false}
      resize()
    }
    renderer.clippingPlanes=data.pilot?.section?[new THREE.Plane(new THREE.Vector3(0,1,0),-target.y)]:[]
    const isolate=Object.values(data.pilot?.view??{}).includes('单显')
    const lifts:Record<string,number>={base:-16,bolts:14,pcba:0,carrier:22,tft:37,controls:62,cover:48,tool:15,nuts:-24,supports:-8,fasteners:12,brackets:18,lid:28,knobs:39,spacer:-8,screw:16,button:25,knob:32,display:20,bracket:14}
    for (const part of rig.children as THREE.Mesh<THREE.BufferGeometry,THREE.MeshStandardMaterial>[]) {
      const role=part.userData.role
      part.quaternion.identity()
      const lift=data.pilot?.through&&role==='fasteners'?39:part.name.startsWith('key_')?20:lifts[data.pilot?.poses?.[part.name]?.role??role]
      part.position.set(0,0,exploded ? lift || 0 : props.designMode && role==='pcba' && !parts.pcba ? data.design.config.support : 0)
      part.visible=!hidden.includes(role) && !(role==='tool' && data.options.diameter)
      const highlight=selected===role || selected===role+':'+part.name
      part.material.color.setHex(highlight?0x3388ff:surface(role,part.name))
      part.material.emissive.setHex(highlight?0x083476:0)
      part.material.transparent=role==='tool' || (focus && role==='carrier')
      part.material.opacity=role==='tool'?.35:part.material.transparent?.68:1
      part.material.depthWrite=!part.material.transparent
      if(data.pilot){
        const state=data.pilot
        const view=state.view?.[part.name]
        const draft=state.draft?.[part.name]
        if(draft){
          const center=part.geometry.boundingBox!.getCenter(new THREE.Vector3())
          const radians=THREE.MathUtils.degToRad
          part.quaternion.setFromEuler(new THREE.Euler(draft.flip?Math.PI:0,0,radians(draft.angle+draft.yaw),'ZYX'))
            .multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,0,1),-radians(draft.angle)))
          part.position.add(center).sub(center.clone().applyQuaternion(part.quaternion)).add(new THREE.Vector3().fromArray(draft.shift))
          part.material.color.setHex(0xd68a17)
        }
        const shift=state.shifts?.[part.name]??state.shifts?.[role]
        if(state.shifts){
          part.visible=!hidden.includes(role)&&(role==='base'||shift!==undefined)
          if(Array.isArray(shift))part.position.set(shift[0],shift[1],shift[2])
          else part.position.z=shift??0
        }
        const delta=state.proposal?.diffs.find((item:any)=>item.kind==='component'&&item.label===part.name)
        if(delta){
          part.position.x=delta.after[0]-delta.before[0]
          part.position.y=delta.after[1]-delta.before[1]
          part.material.color.setHex(0xe88025)
        } else if(state.conflict.includes(part.name)) part.material.color.setHex(0xeb4431)
        else if(!highlight&&state.review[part.name]?.review) part.material.color.setHex(0xb68742)
        if(view==='隐藏'||(isolate&&view!=='单显'))part.visible=false
        if(view==='透明'||(!state.opaque&&((role==='lid'&&part.name==='Cover')||state.poses?.[part.name]?.role==='lid')&&!highlight)){
          part.material.transparent=true
          part.material.opacity=.42
          part.material.depthWrite=false
        }
      }
    }
    dispose(guide)
    if(data.pilot){
      const {tool,proposal,stand}=data.pilot
      if(tool){
        const rod=new THREE.Mesh(new THREE.CylinderGeometry(tool.diameter/2,tool.diameter/2,42,32),
          new THREE.MeshBasicMaterial({color:0x1683df,transparent:true,opacity:.65}))
        rod.rotation.x=Math.PI/2
        rod.position.set(tool.origin[0],tool.origin[1],tool.origin[2]+21+tool.shift)
        guide.add(rod)
      }
      if(proposal){
        const board=data.board
        const left=Math.min(...board.outline.map((point:number[])=>point[0]))
        const back=Math.min(...board.outline.map((point:number[])=>point[1]))
        const [width,depth]=proposal.size
        const outline=[[left,back],[left+width,back],[left+width,back+depth],[left,back+depth],[left,back]]
        const sheet=new THREE.Mesh(boardGeometry({...board,holes:proposal.holes,outline}),
          new THREE.MeshBasicMaterial({color:0x159dcb,transparent:true,opacity:.36,depthTest:false,depthWrite:false}))
        sheet.position.z=stand
        guide.add(sheet)
        for(const diff of proposal.diffs){
          if(diff.kind==='outline')continue
          const height=stand+board.thickness+2
          const vector=new THREE.Vector3(diff.after[0]-diff.before[0],diff.after[1]-diff.before[1],0)
          const distance=vector.length()
          if(!distance)continue
          const arrow=new THREE.ArrowHelper(vector.normalize(),new THREE.Vector3(diff.before[0],diff.before[1],height),distance,0xe36518)
          arrow.traverse(item=>{if(item instanceof THREE.Mesh||item instanceof THREE.Line)item.material.depthTest=false})
          arrow.renderOrder=5
          guide.add(arrow)
        }
      }
    }
    if(props.designMode) addDesignGuide(guide,data.design,data.axes.H3)
    interference=null
    if (props.hit) {
      const [left,back,right,front]=props.hit.bounds_xy
      const [base,top]=props.hit.z_range
      const area=new THREE.Mesh(new THREE.BoxGeometry(Math.max(.1,right-left),Math.max(.1,front-back),Math.max(.1,top-base)),
        new THREE.MeshBasicMaterial({color:0xe74716,transparent:true,opacity:.53,depthTest:false,depthWrite:false}))
      interference=new THREE.Vector3((left+right)/2,(back+front)/2,(base+top)/2)
      area.position.copy(interference)
      area.renderOrder=3
      guide.add(area)
    }
    const xy=data.axes.H3
    anchor=xy && !props.designMode ? new THREE.Vector3(xy[0],xy[1],(data.anchorZ??data.board.thickness)+(exploded?22:0)) : null
    if (anchor && (focus || (!hidden.includes("tool") && data.options.diameter))) {
      const pointer=new THREE.Mesh(new THREE.CylinderGeometry(data.tool/2,data.tool/2,55,48),
        new THREE.MeshBasicMaterial({color:props.blocked?0xf36628:0x1487ed,transparent:true,opacity:.43,depthWrite:false}))
      pointer.rotation.x=Math.PI/2
      pointer.position.set(anchor.x,anchor.y,37)
      guide.add(pointer)
    }
    draw()
  }
  function animate(frame:Frame|null,props:ViewerProps){
    if(!frame){
      if(!playback)return
      playback=false
      lastTool=''
      guide.position.set(0,0,0)
      update(props)
      controls.target.copy(savedCamera.target)
      camera.position.copy(savedCamera.position)
      camera.zoom=savedCamera.zoom
      controls.update()
      resize()
      return
    }
    const {data,result}=props
    if(!playback){
      savedCamera.position.copy(camera.position)
      savedCamera.target.copy(controls.target)
      savedCamera.zoom=camera.zoom
      playback=true
      anchor=null
      dispose(guide)
      controls.target.copy(target).setZ(19)
      camera.position.copy(controls.target).add(new THREE.Vector3(307,-550,480))
      camera.zoom=.96
      controls.update()
      resize()
    }
    for(const part of rig.children as THREE.Mesh<THREE.BufferGeometry,THREE.MeshStandardMaterial>[]){
      const role=part.userData.role
      const id=group(role,part.name,data.screenFirst)
      const shift=displacement(frame,id)
      part.visible=!!shift
      if(!shift)continue
      part.position.set(...shift)
      const moving=id===frame.step.id&&!frame.done
      part.material.color.setHex(moving&&role==='bolts'?0xffb238:surface(role,part.name))
      part.material.emissive.setHex(moving?0x063875:0)
      part.material.opacity=1
      part.material.transparent=false
      part.material.depthWrite=true
    }
    const tool=frame.step.tool?frame.step.id:''
    if(lastTool!==tool){
      lastTool=tool
      dispose(guide)
      function cylinder(radius:number,low:number,high:number,color:number,inner=0){
        const shape=new THREE.Shape()
        shape.absarc(0,0,radius,0,Math.PI*2,false)
        if(inner){
          const hole=new THREE.Path()
          hole.absarc(0,0,inner,0,Math.PI*2,true)
          shape.holes.push(hole)
        }
        const geometry=new THREE.ExtrudeGeometry(shape,{depth:high-low,bevelEnabled:false,curveSegments:24})
        const body=new THREE.Mesh(geometry,new THREE.MeshStandardMaterial({color,roughness:.48,metalness:.2}))
        body.position.z=low
        guide.add(body)
      }
      if(tool==='socket'){
        cylinder(8,16.6,19.1,0x296acc,6.35)
        cylinder(8,19.1,55,0x4576bd,4.3)
      }else if(tool){
        const shoulder=9.5+result.tool.reach
        cylinder(data.tool/2,9.5,shoulder,0x6299d7)
        cylinder(result.tool.holder_d/2,shoulder,result.tool.top_mm,0x1a54b8)
      }
    }
    if(tool){
      const xy=tool==='socket'?data.board.components.ENC1.xy:data.axes[tool.split(':')[1]]
      guide.position.set(xy[0],xy[1],frame.step.offset[2]*frame.remaining)
    }
    draw()
  }
  return {pose,update,animate,close(){
    lost=true
    cancelAnimationFrame(frame)
    controls.dispose()
    observer.disconnect()
    dispose(rig)
    dispose(guide)
    renderer.domElement.remove()
    renderer.dispose()
  }}
}

type ViewerProps={data:any,parts:Parts,selected:string,hidden:string[],exploded:boolean,designMode:boolean,
  present:boolean,stale:boolean,result:any,changeCase:()=>void,
  focus:number,hit:any,blocked:boolean,onPick:(role:string,label:string)=>void,onFocus:()=>void,onReset:()=>void,onExpand:()=>void}

function BoardMap({data,selected,onPick,designMode}:ViewerProps) {
  const {board,design}=data
  const components=Object.entries(board.components)
  const [left,back,right,front]=design.cavity
  const unit=Math.max(right-left,front-back)/110
  const padding=unit*8
  const frame=[left-padding,-front-padding,right-left+padding*2,front-back+padding*2]
  return <svg className="boardMap" viewBox={frame.join(' ')} aria-label="板卡俯视图">
    {designMode && <rect x={left} y={-front} width={right-left} height={front-back} fill="#d7eaff" stroke="#347df4" strokeWidth={unit*.46} strokeDasharray={`${2*unit} ${unit}`}/>}
    {board.cornerRadius?
      <rect x={board.outline[0][0]} y={-board.outline[0][1]} width={board.size[0]} height={board.size[1]} rx={board.cornerRadius} fill="#14665e" stroke="#0a4d48" strokeWidth={unit*.5}/>:
      <polygon points={board.outline.map(([posX,posY]:number[])=>`${posX},${-posY}`).join(' ')} fill="#14665e" stroke="#0a4d48" strokeWidth={unit*.5}/>}
    {design.holes.map((hole:any)=><g key={hole.name}>
      {designMode && <circle cx={hole.xy[0]} cy={-hole.xy[1]} r={design.config.outer/2} fill="#e1aa47"/>}
      <circle cx={hole.xy[0]} cy={-hole.xy[1]} r={hole.diameter/2} fill="#eff5ff"/>
    </g>)}
    {components.map(([ref,item]:any)=>{
      const bounds=data.bounds[ref]
      const active=selected==='pcba:'+ref||selected==='board:'+ref
      return <g key={ref} onClick={()=>onPick('pcba',ref)} style={{cursor:'pointer'}}>
        <title>{ref}　{item.footprint||data.parts[ref]}</title>
        {bounds && <rect x={bounds[0][0]} y={-bounds[1][1]} width={bounds[1][0]-bounds[0][0]} height={bounds[1][1]-bounds[0][1]}
          rx={unit*.5} fill={active?'#276fd8':'#203850'} stroke="#9cc2c3" strokeWidth={unit*.17}/>}
        <circle cx={item.xy[0]} cy={-item.xy[1]} r={unit*.64} fill={active?'#ffcc66':'#9fd8d3'}/>
        {(components.length<=80||active)&&<text x={item.xy[0]} y={-item.xy[1]-1.3*unit} textAnchor="middle" fontSize={unit*2.65}
          fill="white" stroke="#143443" strokeWidth={unit*.65} paintOrder="stroke">{ref}</text>}
      </g>
    })}
    {data.pilot?.proposal?.diffs.map((diff:any)=>diff.kind==='outline'?
      <rect key="outline" x={Math.min(...board.outline.map((point:number[])=>point[0]))}
        y={-Math.min(...board.outline.map((point:number[])=>point[1]))-diff.after[1]} width={diff.after[0]} height={diff.after[1]} fill="none" stroke="#f59224" strokeWidth={unit*.6}/>:
      <g key={diff.label} stroke="#ffb645" strokeWidth={unit*.55}><line x1={diff.before[0]} y1={-diff.before[1]} x2={diff.after[0]} y2={-diff.after[1]}/>
      <circle cx={diff.after[0]} cy={-diff.after[1]} r={unit} fill="none"/></g>)}
    {designMode && design.access && <circle cx={data.axes.H3[0]} cy={-data.axes.H3[1]} r={design.access/2}
      stroke="#fbc357" strokeWidth={unit*.5} fill="none"/>}
    <text x={(left+right)/2} y={-back+padding*.77} textAnchor="middle" fill="#44678c" fontSize={unit*3.2}>
      {board.size.map((value:number)=>Number(value.toFixed(3))).join(' × ')} mm
    </text>
  </svg>
}

export default function Viewer(props:ViewerProps) {
  const host=useRef<HTMLDivElement>(null), marker=useRef<HTMLButtonElement>(null)
  const scene=useRef<ReturnType<typeof createScene>>()
  const [failed,setFailed]=useState(false)
  const [retry,setRetry]=useState(0)
  const [playing,setPlaying]=useState(false)
  const pick=useRef(props.onPick)
  pick.current=props.onPick
  useEffect(()=>{
    try {
      scene.current=createScene(host.current!,marker.current!,(role,label)=>pick.current(role,label))
      host.current!.querySelector('canvas')!.addEventListener('webglcontextlost',()=>setFailed(true))
    } catch {setFailed(true)}
    return ()=>{scene.current?.close();scene.current=undefined}
  },[retry])
  useEffect(()=>{
    try {scene.current?.update(props)} catch {setFailed(true)}
  },[props.data,props.parts,props.hidden,props.selected,props.focus,props.exploded,props.hit,props.designMode,retry])
  useEffect(()=>{scene.current?.pose(props.hit?'hit':props.focus?'H3':'iso')},[props.focus,props.hit,retry])
  return <div className={'viewer'+(playing?' playing':'')}>
    <div ref={host} className="canvas"/>
    <button ref={marker} hidden className={'marker '+(props.blocked?'bad':'')} onClick={props.onFocus} aria-label="定位 H3 安装孔">H3</button>
    {failed && !playing && <><BoardMap {...props}/><div className="fallback"><span>板卡俯视 · 三维不可用</span>
      <button className="mini" onClick={()=>{setFailed(false);setRetry(retry+1)}}>重试三维</button></div></>}
    {!failed && !playing && <><div className="viewtools row">
      <button title="轴测图" onClick={()=>scene.current?.pose('iso')}><Box/>轴测</button>
      <button title="俯视图" onClick={()=>scene.current?.pose('top')}><Scan/>俯视</button>
      <i/><button title="分离零件，仅供查看" className={props.exploded?'active':''} onClick={props.onExpand}><Layers/>分解</button>
      <button title="恢复初始视图" onClick={()=>{props.onReset();scene.current?.pose('iso')}}><RotateCcw/></button>
    </div>
    <div className="zoom">
      <button title="放大" onClick={()=>scene.current?.pose('in')}><Plus/></button>
      <button title="缩小" onClick={()=>scene.current?.pose('out')}><Minus/></button>
      <button title="适应窗口" onClick={()=>scene.current?.pose('iso')}><Focus/></button>
    </div></>}
    {props.present&&<Playback key={props.data.snapshot+String(props.stale)} {...props} failed={failed}
      active={setPlaying} paint={frame=>scene.current?.animate(frame,props)}/>}
  </div>
}
