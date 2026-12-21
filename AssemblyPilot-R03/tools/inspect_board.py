from board import ROOT,OUT,parts,holes,pads
from build123d import import_step,GeomType
import math,json,hashlib
P=ROOT/'checks'
def read(name):return json.loads((P/(name+'.json')).read_text(encoding='utf8'))
assert read('client-pcbs')['pass'] and not read('client-sheets')['drc']
pcb=json.loads(read('pcb-net'))
sch=read('sch-net')
p1={(c['props']['Designator'],k):v['net'] for c in pcb['components'].values() for k,v in c['pinInfoMap'].items()}
p2={}
for block in sch.split('(')[1:]:
 lines=block.strip().splitlines()
 for l in lines[1:]:
    if l.startswith(')'):break
    if l.strip():p2[tuple(l.split()[0].split('-'))]=lines[0].strip()
assert p1=={(ref,n):net for net,x,y,d,ref,n in pads}
assert p2=={k:v for k,v in p1.items() if v},(p1,p2)
s=import_step(OUT/'STEP/00_eda_board.step')
bb=s.bounding_box()
print('Native PCB',len(s.solids()),bb)
rims=[(*list(e.arc_center)[:2],e.radius) for e in s.edges() if e.geom_type==GeomType.CIRCLE]
drills={}
for r,(x,y) in holes.items():
    u,v,d=min(rims,key=lambda p:math.hypot(p[0]-x,p[1]-y))
    assert math.dist((x,y),(u,v))<.001 and abs(2*d-2.9)<.001
    drills[r]=[round(u,6),round(v,6),round(d*2,6)]
print(drills)
print('slots',sorted(set(tuple(round(t,3) for t in p) for p in rims if p[2]>.9 and p[0]>80 and 30<p[1]<38)))
assert len(s.solids())==1 and s.is_valid
report=dict(native_size=list(bb.size),datum='PCB x,y; translate Z +6 mm in chassis',drill_x_y_d=drills,step_solids=len(s.solids()),matches_SCH_and_PCB=len(p2),unused=['U1.10','U1.14','J1.9'],nets=len(set(p2.values())),pcbDRC=read('client-pcbs')['pass'],schDRC=read('client-sheets')['drc'],sha256={str(f.relative_to(OUT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in (OUT/'PanelR03').rglob('*.*')})
slots=sorted(set(tuple(round(value,3) for value in point) for point in rims if point[2]>.9 and point[0]>80 and 30<point[1]<38))
assert slots==[(x,y,1.1) for x in (85.4,98.6) for y in (32.8,35.2)],slots
assert read('client-pcbs')['pours']==2 and read('client-pcbs')['poured']>=2
report['slot_arc_centers_and_radius']=slots
(P/'board_check.json').write_text(json.dumps(report,indent=2))
print(report)
