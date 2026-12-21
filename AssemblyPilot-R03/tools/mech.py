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
floor+=box(-6.3,36.5,0,7.4,49,16.6)
floor+=box(-9.35,36.5,16,1.3,49,5)
floor+=box(-6.3,36.5,18.9,7.4,49,2.3)
floor+=box(-6.3,12,16,7.4,2,3)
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
        obj=box(x,y,10.1,17.8,21,1.2)+box(x,y-2,11.3,15,14,3)+box(x,65,11.3,9,7.2,3.4)
        for dx in (-7.62,7.62):obj+=box(x+dx,y,7.6,2.54,17.78,2.5)
    elif r=='ENC1':
        shaft=cyl(x,y,21.1,6,13)-box(x,y+4.5,24.1,8,6,11)
        obj=box(x,y,7.6,p['w'],16,6.5)+cyl(x,y,14.1,7,7)+shaft
    elif r=='J2':obj=box(x,y-.9,8.6,12.1,4.5,15)+box(x,y,7.6,8.2,.6,1)
    elif r=='J1':
        obj=box(x,y,7.6,2.65,26.1,8.5)
        for i in range(10):obj-=box(x,y+(4.5-i)*2.54,9.6,1.05,1.05,7)
    elif r=='SW1':obj=box(x,y,7.6,6,6,3.5)+cyl(x,y,11.1,3.5,1.5)
    elif r=='C2':obj=cyl(x,y,7.6,5,8)
    else:obj=box(x,y,7.6,p['w'],p['h'],p['z'])
    pcparts.append(named(obj,r,slate if r[0] in 'UJ' else dark))
board=named(pcb,'PCB_110x66x1.6',teal)
pcba=group('PCBA',board,*pcparts)
save(pcba,'02_pcba_proxy')
feet=group('Bonded sleeves',*ferrules);save(feet,'03_sleeves')
screws=group('M2.5 envelope',*bolts);save(screws,'04_fasteners')
# HS180S10B, clockwise. CN1 setback estimated at 1.5 mm from the dimensioned drawing.
mounts=[(x,y) for x in (13.5,64.5) for y in (18,48)]
module=box(39,33,18.6,56,35,1.2)
for x,y in mounts:module-=cyl(x,y,18,2,3)
header=box(65.5,33,16.1,2.5,25.4,2.5)
for i in range(10):header+=box(65.5,44.43-i*2.54,10.1,.64,.64,6)
display=group('TFT',named(module,'TFT module PCB',teal),
    named(box(39.53,33,19.8,42.94,34.5,2.5),'TFT glass',lcdblue),
    named(header,'CN1 header',dark),named(box(39,33,15.6,42,26,3),'TFT rear clearance',slate))
save(display,'05_display_proxy')
def bracket(tag):
    # Open-ended yoke keeps the vertical J1 path clear. Left short edge supports the module.
    s=box(26.875,33,16.6,70.25,40,2)-box(41,33,16,48,29,4)
    s-=box(12.5,33,16,3.5,26.5,4)
    for y0 in (14.1,51.9):s+=box(34,y0,18.6,52,1.8,1.7)
    if tag in ['C','C2']:
        s+=box(22,5,16.6,6,20,2)
        s+=box(22,-3,0,6,4,17)
    if tag=='A':s-=cyl(5,33,15,12,5)
    if tag=='C2':s-=cyl(5,33,15,9,5)
    return named(s,'Carrier_'+tag,yellow)
trays={k:bracket(k) for k in ['A','B','C','C2']}
for k,v in trays.items():save(v,'06_carrier_'+k)
lid=box(55,33,0,136,90,28,7)-box(55,33,-1,131.6,85.6,27,5)
for x,y in corners:
    lid+=cyl(x,y,0,7.6,26.5)
    lid-=cyl(x,y,-1,2.1,11)
lid+=box(16,54.8,17,6,3,10)
# Left and right anti-lift stops sit over the bare end strips, not on the glass.
for y in (21,45):
    for x in (15.8,62.3):lid+=box(x,y,20.15,2,3,6.2)
lid-=box(42.32,32.96,24,38,31,6,1)
# M7 shoulder bears on underside of a 2 mm recessed panel. Nut fitted from above.
lid+=cyl(92,34,14.1,21,13);lid-=cyl(92,34,13,7.7,18);lid-=cyl(92,34,16.1,18,14)
lid+=cyl(92,13,18,12,9);lid-=cyl(92,13,17,8.8,13)
lid-=box(82,76,-1,19,10,20)
for i in range(6):
    lid-=box(28.5+3*i,4,24,1.6,12,6,.65)
    lid-=box(28.5+3*i,-11,9,1.6,5,14)
cover=named(lid,'Top / vent + recessed encoder',white);save(cover,'07_cover')
key=named(cyl(92,13,12.9,5,3.6)+cyl(92,13,16.5,10.6,1.1)+cyl(92,13,17.6,8,12.4),'Key plunger',yellow)
knob=named(cyl(92,34,28.8,22,11)-(cyl(92,34,28,6.3,9)-box(92,38.7,27,9,6,12)),'Knob',dark)
lock=named(cyl(92,34,16.1,12.4,2.7)-cyl(92,34,16,7.2,3),'M7 washer nut',yellow)
controls=group('Controls',key,knob,lock);save(controls,'08_controls');save(key,'08a_key');save(knob,'08b_knob')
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
chk('B rail entry swept plate vs populated board',box(26.875,78,16.6,70.25,130,7.1),pcba)
chk('C2 board horizontal swept slab vs carrier',box(120,33,6,240,66,1.6),trays['C2'])
for r,p in parts.items():
    high=box(p['x']+65,p['y'],7.6,p['w']+130,p['h'],p['z'])
    chk('C2 swept '+r+' vs bracket',high,trays['C2'])
chk('screen vs PCBA',display,pcba)
checks['C minus C2 mm3']=round(trays['C'].volume-trays['C2'].volume,5)
assert abs(checks['C minus C2 mm3']-math.pi*4.5**2*2)<.0001
assembly=group('Panel R03 / C2',base,pcba,feet,screws,trays['C2'],display,cover,controls)
save(assembly,'PanelR03_C2')
# Fault-injection copy: mating connector J1 and its height are deliberately absent.
missing=group('D1 missing J1',board,*[p for p in pcparts if p.label!='J1'])
save(missing,'D1_missing_J1')
assert report['02_pcba_proxy']['solids']-report['D1_missing_J1']['solids']==1
(ROOT/'checks/geometry.json').write_text(json.dumps(dict(STEP=report,witness_mm3=checks),indent=2))
print(len(report),'STEP read back',len(checks),'references', {k:v for k,v in checks.items() if v})
