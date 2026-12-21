from board import OUT,ROOT,parts,holes
from pathlib import Path
import json,hashlib
G=json.loads((ROOT/'checks/geometry.json').read_text())
def write(file,x):file.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
def expect(k,yes=False):
 v=G['witness_mm3'][k]
 assert (v>1e-5)==yes,(k,v)
for k in G['witness_mm3']:
 expect(k,k in ['B tool vs carrier','C tool vs carrier','C intermediate +36Y vs PCB','C2 intermediate +36Y vs PCB','C minus C2 mm3'])
D=OUT/'cases';D.mkdir(exist_ok=True)
matrix=[
('A','A',['P','T','S'],'feasible',['P','T','S']),
('B','B',['P','S','T'],'reorder',['P','T','S']),
('C','C',['P','T','S'],'infeasible_within_declared_scope',None),
('C2','C2',['P','T','S'],'reorder',['S','P','T']),
('D1','A',['P','T','S'],'review_missing_J1',None),
('D2','A',['P','T','S'],'review_alignment_H5',None)]
for name,tag,order,result,solution in matrix:
 files=dict(base='01_base',pcba='02_pcba_proxy' if name!='D1' else 'D1_missing_J1',sleeves='03_sleeves',bolts='04_fasteners',tft='05_display_proxy',carrier='06_carrier_'+tag,cover='07_cover',controls='08_controls',tool='09_H3_probe')
 paths={k:'../STEP/'+v+'.step' for k,v in files.items()}
 for path in paths.values():assert (D/path).is_file()
 geom=(D/paths['pcba']).read_text()
 assert ("PRODUCT('J1'" in geom)==(name!='D1')
 references={r:dict(source='simplified_envelope',height_mm=p['z']) for r,p in parts.items() if r!='J1' or name!='D1'}
 data=dict(case=name,revision='R0.3',status='reference_only_not_released',unit='mm',project='../PanelR03/PanelR03.eprj3',files=paths,
           datum='PCB nominal lower-left XY, floor top Z=0. STEP proxy coordinates already registered.',
           targets={r:[*holes[r],7.6] for r in ('H1','H2','H4')},
           check=dict(id='H5',xyz=[106 if name=='D2' else 105,61,7.6],fixture_threshold_mm=0.1),
           required=list(parts),models=references,
           mounting=dict(bore_d=2.9,axes=holes,tool_d=6.4,reach=45,holder_d=16,source='nominal; measurement pending'),
           actions=dict(P=dict(group=['pcba','sleeves'],from_offset=[130,0,0]),S=dict(group=['carrier'],from_offset=[0,90,0]),T=dict(requires=['P'],operation='H3 screw and tool in -Z; tool retract +Z',xy=holes['H3'])),
           scope='P/S/T assumed rigid. Other screws after P/S/T, then vertical CN1 insertion, cover, M7 hardware and knob. Antenna pending. D cases replace inputs on A, never overwrite production files.',
           requested=order,expected=dict(result=result,legal_example=solution,restore_to='A' if name.startswith('D') else None))
 write(D/(name+'.json'),data)
write(OUT/'cases'/'index.json',dict(origin='Independent design reference; not an AssemblyPilot output',actions={'P':'主板就位','S':'屏幕支架滑入','T':'锁紧 H3'},permutations=['PTS','PST','SPT'],prerequisite='P before T',excluded={'TPS':'T before P','TSP':'T before P','STP':'T before P'},expected={'A':['PTS','PST','SPT'],'B':['PTS'],'C':[],'C2':['SPT'],'D1':'待复核 J1','D2':'待复核 H5'},reasons={'B':'T before S','C':'S before P; P before T; T before S','C2':'S before P; P before T'}))
print('6 fixture descriptions and',len(G['witness_mm3']),'CAD reference values verified')
