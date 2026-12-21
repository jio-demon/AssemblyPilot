"""Dimensioned packaging study. Generates native B-Rep STEP only, no render."""
from board import ROOT,OUT,parts,holes,pads
import json,math
from build123d import Box,Cylinder,Pos,Align,Compound,Color,Axis,fillet,export_step,import_step
D=OUT/'STEP';D.mkdir(exist_ok=True)
def box(x,y,z,w,d,h,r=0):
    s=Box(w,d,h,align=(Align.CENTER,Align.CENTER,Align.MIN))
    if r:s=fillet(s.edges().filter_by(Axis.Z),r)
    return Pos(x,y,z)*s
def cyl(x,y,z,d,h):
    return Pos(x,y,z)*Cylinder(d/2,h,align=(Align.CENTER,Align.CENTER,Align.MIN))
def named(s,label,color):
    s.label=label;s.color=Color(color);return s
def group(label,*items):return Compound(label=label,children=list(items))
def save(s,name):
    assert s.is_valid and s.volume>0,name
    export_step(s,D/(name+'.step'))
    check=import_step(D/(name+'.step'))
    assert check.is_valid and abs(check.volume-s.volume)<0.02,name
    bb=check.bounding_box()
    report[name]=dict(solids=len(check.solids()),volume_mm3=round(check.volume,3),size_mm=[round(v,4) for v in bb.size])
def common(a,b):
    v=a.intersect(b)
    return 0 if v is None else round(sum(t.volume for t in v.solids()),5)
report={}
teal='#13877d';white='#e2e5df';dark='#213849';yellow='#dfa043';slate='#506476';lcdblue='#0d2030'
# Case datum at top face of bottom plate. Standoffs are preattached to PCBA.
corners=[(-6,-5),(-6,71),(116,-5),(116,71)]
floor=box(55,33,-4,136,90,4,7)
for x,y in holes.values():floor-=cyl(x,y,-4.2,2.1,4.6)
for x,y in corners:floor-=cyl(x,y,-4.2,2.9,4.6)
# Left rail with insertion from +Y and stop at Y=13.
floor+=box(-6.3,36.5,0,7.4,49,18.4)
floor+=box(-9.35,36.5,18,1.3,49,5)
floor+=box(-6.3,36.5,20.7,7.4,49,2.3)
floor+=box(-6.3,12,18,7.4,2,3)
base=named(floor,'Bottom / rail',slate);save(base,'01_base')
native=import_step(D/'00_eda_board.step')
assert native.is_valid and len(native.solids())==1
# Preserve XY and set Z datum at component seating surface, absorbing 0.05 um in sleeve height.
bottom=7.6-native.bounding_box().max.Z
pcb=Pos(0,0,bottom)*native
ferrules=[];bolts=[]
for name,(x,y) in holes.items():
    ferrules.append(named(cyl(x,y,0,6,bottom)-cyl(x,y,-1,2.9,8),'Sleeve_'+name,yellow))
    bolts.append(named(cyl(x,y,-2.4,2.5,10)+cyl(x,y,7.6,4.8,1.9),name,'#dba739' if name=='H3' else '#b6c4cd'))
pcparts=[]
for r,p in parts.items():
    x,y=p['x'],p['y']
    if r=='U1':
        obj=box(x,y,10.1,17.8,21,1.2)+box(x,y-2,11.3,15,14,3)+box(x,64,11.3,9,7.2,3.4)
        for dx in (-7.62,7.62):obj+=box(x+dx,y,7.6,2.54,17.78,2.5)
    elif r=='ENC1':
        obj=box(x,y,7.6,p['w'],16,6.5)+cyl(x,y,14.1,7,7)+cyl(x,y,21.1,6,13)
    elif r=='SW1':obj=box(x,y,7.6,6,6,3.5)+cyl(x,y,11.1,3.5,1.5)
    elif r=='C2':obj=cyl(x,y,7.6,5,8)
    else:obj=box(x,y,7.6,p['w'],p['h'],p['z'])
    pcparts.append(named(obj,r,slate if r[0] in 'UJ' else dark))
board=named(pcb,'PCB_110x66x1.6',teal)
pcba=group('PCBA',board,*pcparts)
save(pcba,'02_pcba_proxy')
feet=group('Bonded sleeves',*ferrules);save(feet,'03_sleeves')
screws=group('M2.5 envelope',*bolts);save(screws,'04_fasteners')
mounts=[(14.25,18.5),(14.25,47.5),(65.75,18.5),(65.75,47.5)]
module=box(40,33,20.4,56.54,34.04,1.6)
screen_hardware=[]
for index,(left,front) in enumerate(mounts,1):
    module-=cyl(left,front,20,3,3)
    # Threads replaced by the major diameter. Nut uses its circumscribed envelope.
    fastener=cyl(left,front,16,2.5,6)+cyl(left,front,22,4.8,1.9)
    nut=cyl(left,front,16.4,6,2)-cyl(left,front,16,2.5,3)
    screen_hardware.extend([named(fastener,f'LCD_M2_5_{index}',slate),
                            named(nut,f'LCD_nut_{index}',yellow)])
plug=box(21.2,33,12.4,8.8,20.2,8)
bend=box(25,33,9,14,20,3.4)+box(29,47,9,6,14,3.4)+box(29,52.5,12.4,6,3,11.6)
display=group('TFT',named(module,'TFT module PCB',teal),
              named(box(40,33,22,45.9,34.04,2.85),'TFT glass',lcdblue),
              named(plug,'PH8 mated envelope',dark),
              named(box(39.8,33.2,19.8,3.8,10.6,.6),'LCD rear parts',slate),
              named(bend,'LCD lead clearance','#d78949'),*screen_hardware)
save(display,'05_display_proxy')
def bracket(tag):
    s=box(31,33,18.4,78.5,40,2)
    s-=box(21.2,33,18,10.8,22.2,3,.9)
    s-=box(39.8,33.2,18,5.4,12.4,3,.9)
    s-=box(29,51.5,18,8,7,3,1)
    for left,front in mounts:
        s-=cyl(left,front,18,3.2,3)
    if tag in ['C','C2']:
        s+=box(22,5,18.4,6,20,2)
        s+=box(22,-3,0,6,4,18.8)
    if tag=='A':s-=cyl(5,33,17,12,6)
    if tag=='C2':s-=cyl(5,33,17,9,6)
    return named(s,'Carrier_'+tag,yellow)
trays={k:bracket(k) for k in ['A','B','C','C2']}
for k,v in trays.items():save(v,'06_carrier_'+k)
# Cover has open-bottom USB aperture to permit a vertical drop.
lid=box(55,33,0,136,90,28,7)-box(55,33,-1,131.6,85.6,27,5)
for x,y in corners:
    lid+=cyl(x,y,0,7.6,26.5)
    lid-=cyl(x,y,-1,2.1,11)
lid+=box(16,54.8,18.7,6,3,8)
lid-=box(40,33,24,37,30,6,1.4)
lid-=cyl(92,34,23,8.6,8)
lid+=cyl(92,13,18,12,9);lid-=cyl(92,13,17,8.8,13)
lid-=box(82,76,-1,17,10,19)
# Sensor module carried on underside of lid with a small air volume under slots.
for i in range(7):lid-=box(34+3*i,1,24,1.5,12,6,.65)
cover=named(lid,'Top / vent + controls',white);save(cover,'07_cover')
sht=named(box(43,1,18,25.4,17.8,7.5),'SHT40 breakout envelope',teal)
key=named(cyl(92,13,12.9,5,3.6)+cyl(92,13,16.5,10.6,1.1)+cyl(92,13,17.6,8,12.4),'Key plunger',yellow)
knob=named(cyl(92,34,28.8,22,11)-cyl(92,34,28,6.2,9),'Knob',dark)
controls=group('Cover inserts',sht,key,knob);save(controls,'08_controls')
probe=named(cyl(5,33,9.5,6.4,45)+cyl(5,33,54.5,16,36),'Nominal PH1 keepout','#e2714d');save(probe,'09_H3_probe')

# Stage 0 independent reference fixtures, not the AssemblyPilot search algorithm.
checks={}
def chk(label,a,b,want=False):
    value=common(a,b);checks[label]=value
    if (value>1e-5)!=want:print('UNEXPECTED',label,value,flush=True)
# Static interferences in each variant. Threads intentional; screw compared only above floor.
chk('cover vs pcba',cover,pcba);chk('cover vs controls',cover,controls);chk('base vs cover',base,cover)
chk('controls vs pcba',controls,pcba);chk('PCBA vs screws',pcba,screws);chk('feet vs screws',feet,screws)
chk('H3 vs base rail',probe,base)
for k,s in trays.items():
    chk(k+' tool vs carrier',probe,s,k in ['B','C'])
    chk(k+' final vs board',s,pcba)
    chk(k+' final vs base',s,base)
    chk(k+' final vs controls',s,controls)
    chk(k+' final vs lid',s,cover)
    chk(k+' final vs screws',s,screws)
    chk(k+' intermediate +36Y vs PCB',Pos(0,36,0)*s,board,k in ['C','C2'])
    chk(k+' final vs screen',s,display)
chk('slot vs screen',probe,display)
chk('base vs feet',base,feet)
chk('base vs PCBA',base,pcba)
chk('lid vs display',cover,display)
chk('lid vs base hardware head area',cover,screws)
chk('controls vs display',controls,display)
chk('cover vs feet',cover,feet)
chk('sleeves vs pcb',feet,board)
chk('key vs button at rest',key,pcba)
chk('C tab final vs feet',trays['C'],feet)
# Orthogonal projection of swept low parts. The peg spans x=19..25,y=-5..-1 at rest.
chk('B rail entry swept plate vs populated board',box(30.375,78,18.4,77.25,130,7.1),pcba)
chk('C2 board horizontal swept slab vs carrier',box(120,33,6,240,66,1.6),trays['C2'])
for r,p in parts.items():
    high=box(p['x']+65,p['y'],7.6,p['w']+130,p['h'],p['z'])
    chk('C2 swept '+r+' vs bracket',high,trays['C2'])
    chk('C2 swept '+r+' vs screen',high,display)
checks['C minus C2 mm3']=round(trays['C'].volume-trays['C2'].volume,5)
assert abs(checks['C minus C2 mm3']-math.pi*4.5**2*2)<.0001
assembly=group('Panel R02 / C2',base,pcba,feet,screws,trays['C2'],display,cover,controls)
save(assembly,'PanelR02_C2')
# Fault-injection copy: mating connector J1 and its height are deliberately absent.
missing=group('D1 missing J1',board,*[p for p in pcparts if p.label!='J1'])
save(missing,'D1_missing_J1')
assert report['02_pcba_proxy']['solids']-report['D1_missing_J1']['solids']==1
(ROOT/'checks/geometry.json').write_text(json.dumps(dict(STEP=report,witness_mm3=checks),indent=2))
print(len(report),'STEP read back',len(checks),'references', {k:v for k,v in checks.items() if v})
