const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const {buildSync} = require('esbuild')
const cache=process.argv[2]
const read=file=>JSON.parse(fs.readFileSync(file,'utf8'))
const source=fs.readFileSync('ui/Viewer.tsx','utf8')
  .replace('new THREE.WebGLRenderer(', 'new globalThis.NoPixels(')
const code=buildSync({stdin:{contents:source+"\nexport {createScene,boardGeometry}; export {sequence,frameAt} from './motion'",loader:'tsx',resolveDir:path.resolve('ui')},
  bundle:true,platform:'node',format:'cjs',write:false}).outputFiles[0].text
const api={}
new Function('module','require',code)(api,require)
const rounded=api.exports.boardGeometry({outline:[[0,0],[96.52,0],[96.52,-49.53],[0,-49.53],[0,0]],
  cornerRadius:3.302,thickness:1.6,holes:[]})
const vertices=rounded.attributes.position
let area=0
for(let index=0;index<vertices.count;index+=3){
  if([0,1,2].some(delta=>vertices.getZ(index+delta)<1))continue
  const edge=(axis,delta)=>vertices.getComponent(index+delta,axis)-vertices.getComponent(index,axis)
  area+=Math.abs(edge(0,1)*edge(1,2)-edge(0,2)*edge(1,1))/2
}
assert(Math.abs(area-(96.52*49.53-(4-Math.PI)*3.302**2))<.15)
rounded.dispose()
if(!cache)process.exit(0)
let renderFrame
let canvas
let modelCount
let rig,guide
let selected
globalThis.devicePixelRatio=1
globalThis.ResizeObserver=class {observe(){} disconnect(){}}
globalThis.requestAnimationFrame=callback=>{renderFrame=callback;return 1}
globalThis.cancelAnimationFrame=()=>{}
globalThis.NoPixels=class {
  constructor(){
    canvas=this.domElement={style:{},addEventListener(){},removeEventListener(){},getRootNode(){return this},
      getBoundingClientRect(){return {left:0,top:0,width:720,height:600}},remove(){}}
  }
  setPixelRatio(){}
  setSize(){}
  dispose(){}
  render(scene,camera){
    scene.updateMatrixWorld()
    camera.updateMatrixWorld()
    modelCount=scene.children[0].children.length
    ;[rig,guide]=scene.children
    for(const part of scene.children[0].children){
      part.geometry.computeBoundingBox()
      assert(Number.isFinite(part.geometry.boundingBox.max.z))
    }
  }
}
const marker={style:{}}
const host={clientWidth:720,clientHeight:600,appendChild(){},getBoundingClientRect(){return canvas.getBoundingClientRect()}}
const viewer=api.exports.createScene(host,marker,(role,label)=>{selected=[role,label]})
for(const [rev,scheme] of [['02','C'],['02','C2'],['03','C2']]){
  const report=read(`../AssemblyPilot-R${rev}/reports/${scheme}.json`)
  const parts={}
  for(const [role,hash] of Object.entries(report.sha256)){
    if(role!=='native')parts[role]=read(path.join(cache,hash+'-2.json'))
  }
  const data={key:rev+scheme,axes:report.tool.axes,board:report.board,anchorZ:20.4,options:{},tool:6.4,roles:Object.keys(parts),screenFirst:rev==='02'}
  const props={data,parts,result:report,selected:'',hidden:['tool','cover','controls'],exploded:false,focus:0}
  viewer.update(props)
  renderFrame()
  assert(!marker.hidden && modelCount>20)
  viewer.update({...props,focus:1,hidden:[...props.hidden,'tft']})
  viewer.pose('H3')
  renderFrame()
  assert(Math.abs(parseFloat(marker.style.left)-50)<.001)
  assert(Math.abs(parseFloat(marker.style.top)-50)<.001)
  selected=null
  canvas.onpointerdown({clientX:360,clientY:300})
  canvas.onpointerup({button:0,clientX:360,clientY:300})
  assert(selected)
  console.log(scheme,modelCount,selected)
  data.design={inner:[114,70,36],cavity:[-2,-2,112,68],holes:report.board.holes,config:{support:6,outer:6}}
  viewer.update({...props,designMode:true})
  renderFrame()
  assert(marker.hidden)
  viewer.pose('iso')
  const steps=api.exports.sequence(data,report,parts)
  assert.equal(steps.length,scheme==='C'?0:rev==='03'?17:14)
  if(!steps.length)continue
  let elapsed=0
  const role=name=>rig.children.filter(item=>item.userData.role===name)
  for(const step of steps){
    viewer.animate(api.exports.frameAt(steps,elapsed+step.duration*.5),props)
    renderFrame()
    if(step.id==='S'){
      assert(role('carrier')[0].position.y>0)
      assert.equal(role('tft')[0].visible,rev==='02')
    }
    if(step.id==='P')assert(role('pcba')[0].position.x>0)
    if(step.id==='display')assert(role('tft')[0].position.z>0)
    if(step.tool){
      assert.equal(guide.children.length,2)
      assert.equal(guide.position.z,0)
      assert.equal(guide.position.x,step.id==='socket'?data.board.components.ENC1.xy[0]:data.axes[step.id.split(':')[1]][0])
    }
    elapsed+=step.duration
  }
  viewer.animate(api.exports.frameAt(steps,elapsed),props)
  renderFrame()
  assert(rig.children.every(item=>item.visible===(item.userData.role!=='tool')&&item.position.length()===0))
  assert(!guide.children.length)
  viewer.animate(null,props)
  renderFrame()
  assert(!role('cover')[0].visible)
  console.log(rev,steps.length,elapsed,'ms')
}
if(process.argv[3]){
  const profile=process.argv[3]
  const folders=fs.readdirSync(path.join(profile,'models'),{recursive:true})
  const records=folders.filter(name=>name.endsWith('record.json')).map(name=>path.join(profile,'models',name))
  const recordPath=records.find(file=>read(file).task==='manual'&&read(file).full)
  const record=read(recordPath)
  const parts={}
  for(const [role,sha] of Object.entries(record.meshes)){
    parts[role]=read(path.join(path.dirname(recordPath),'..','meshes',sha+'.json'))
  }
  const board={outline:[[0,0],[50,0],[50,30],[0,30],[0,0]],thickness:1.6}
  const pilot={review:record.evidence,conflict:[],stand:record.params.stand}
  const data={board,axes:{},options:{},pilot,key:record.id}
  const props={parts,data,selected:'',hidden:[],exploded:false,focus:0}
  const update=()=>{viewer.update(props);renderFrame()}
  update()
  assert.equal(modelCount,Object.keys(record.report.byLabel).length)
  const part=name=>rig.children.find(item=>item.name===name)
  assert(part('key_SW1')&&part('Cover')&&part('J1'))
  const original=part('J1')
  data.key='next-shell'
  update()
  assert.equal(part('J1'),original)
  pilot.shifts={board:12,supports:0}
  update()
  assert.equal(part('J1').position.z,12)
  assert(!part('Cover').visible)
  pilot.shifts={board:0,supports:0,Washer1:0,Screw1:5}
  update()
  assert.equal(part('Screw1').position.z,5)
  assert(!part('Screw2').visible)
  pilot.tool={...record.report.motions.find(item=>item.tool),shift:2}
  update()
  assert.equal(guide.children[0].position.z,pilot.tool.origin[2]+23)
  delete pilot.tool
  delete pilot.shifts
  pilot.proposal={holes:[],size:[54,32],diffs:[{kind:'component',label:'J1',before:[7.5,15],after:[8.5,15]}]}
  update()
  assert.equal(part('J1').position.x,1)
  assert.equal(guide.children.length,2)
  const trial=read(records.find(file=>read(file).task==='trial'))
  props.parts={board:parts.board,mechanical:read(path.join(path.dirname(recordPath),'..','meshes',trial.meshes.mechanical+'.json'))}
  delete pilot.proposal
  data.key=trial.id
  pilot.shifts={board:[0,0,0],M01:[-42,0,0]}
  update()
  assert.equal(part('M01').position.x,-42)
  assert(!part('M02').visible)
  assert.equal(part('J1'),original)
  delete pilot.shifts
  pilot.draft={M01:{shift:[2,0,1],angle:0,flip:false,yaw:90}}
  pilot.view={M02:'隐藏'}
  pilot.section=true
  update()
  assert(!part('M02').visible)
  assert(Math.abs(part('M01').rotation.z-Math.PI/2)<1e-5)
  assert.equal(part('M01').position.z,1)
  pilot.draft={}
  pilot.view={M02:'单显'}
  pilot.detail=true
  update()
  assert(Math.abs(part('M01').rotation.z)<1e-8)
  assert(part('M02').visible&&!part('J1').visible)
  assert.equal(part('M01').children.length,0)
  console.log('AI',modelCount,'parts / keyed motion / driver / PCB delta')
}
viewer.close()
