const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const {buildSync} = require('esbuild')
const cache=process.argv[2]
const read=file=>JSON.parse(fs.readFileSync(file,'utf8'))
const source=fs.readFileSync('ui/Viewer.tsx','utf8')
  .replace('new THREE.WebGLRenderer(', 'new globalThis.NoPixels(')
const code=buildSync({stdin:{contents:source+"\nexport {createScene}; export {sequence,frameAt} from './motion'",loader:'tsx',resolveDir:path.resolve('ui')},
  bundle:true,platform:'node',format:'cjs',write:false}).outputFiles[0].text
const api={}
new Function('module','require',code)(api,require)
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
viewer.close()
