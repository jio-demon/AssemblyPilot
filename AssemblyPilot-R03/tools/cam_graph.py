"""Cross-check the actual CAM track endpoints and pad flashes against both physical and logical pin positions."""
from pathlib import Path
import json,zipfile,re,collections,hashlib,math
root=Path(__file__).resolve().parents[1];b=json.loads((root/'stage0/board.json').read_text()); audit=json.loads((root/'checks/recheck.json').read_text('utf8'))
source=root/'checks/PanelR03-CAM-review.zip';assert audit['cam']['sha256']==hashlib.sha256(source.read_bytes()).hexdigest()
pts={}; edges={}; graph=collections.defaultdict(set);holes={};signatures={}
for r,c in b['parts'].items():
 for p in c['pins']:
  xy=(round(c['x']+p['x'],5), round(c['y']+p['y'],5));ref=r+'.'+p['num'];assert xy not in pts;pts[xy]=(ref,p['net'],p['od']);holes[xy]=p['net']
for n,x,y in b['vias']:assert (x,y) not in holes;holes[x,y]=n
def edge(l,a,b):return (l,*sorted((a,b)))
for n,l,x,y,u,v,w in b['traces']:
 k=edge(l,(x,y),(u,v));assert k not in edges;edges[k]=(n,w)
seen=set()
with zipfile.ZipFile(source) as z:
 for l,layer in enumerate(['TopLayer.GTL','BottomLayer.GBL']):
  g=z.read('Gerber_'+layer).decode();tools={k:float(v) for k,v in re.findall(r'%ADD(\d+)C,([\d.]+)\*%',g)}
  for section in ['Pad','Via','Track']:
   block=g.split(f'G04 {section} Start*')[1].split(f'G04 {section} End*')[0];hits={};prev=None
   for line in block.strip().splitlines():
    if line.startswith('G54D'):d=tools[line[4:-1]];continue
    m=re.fullmatch(r'G01X(\d+)Y(\d+)D0([123])\*',line);assert m,line;xy=tuple(int(s)/1e5 for s in m.groups()[:2]);op=m[3]
    if op=='3':hits[xy]=d
    if op=='1':
     k=edge(l,prev,xy);n,width=edges[k];assert abs(width-d)<1e-5;seen.add(k)
     a,bp=(l,*prev),(l,*xy)
     for v in [a,bp]:
      assert signatures.setdefault(v,n)==n
      if v[1:] in holes:assert n==holes[v[1:]]
     graph[a].add(bp);graph[bp].add(a)
    prev=xy
   if section=='Pad':
    assert all(abs(hits[xy]-d)<.00001 for xy,(_,_,d) in pts.items());assert set(hits)-set(pts)==set(map(tuple,b['holes'].values()))
   if section=='Via':assert hits=={(x,y):.8 for _,x,y in b['vias']}
assert len(seen)==len(edges)
for x,y in holes:
 a,bp=(0,x,y),(1,x,y);graph[a].add(bp);graph[bp].add(a)
clusters=[];visited=set()
for key in graph:
 if key in visited:continue
 reached=set();pending=[key]
 while pending:
  v=pending.pop()
  if v not in reached: reached.add(v);pending.extend(graph[v])
 visited.update(reached);names={holes[v[1:]] for v in reached if v[1:] in holes};assert len(names)==1,names;net=names.pop();pins=sorted({pts[v[1:]][0] for v in reached if v[1:] in pts})
 if net and pins:assert pins==sorted(audit['independent_netlist'][net].split()),(net,pins)
 if not pins:assert net=='GND' and len(reached)==2
 if not net:assert len(pins)==1 and len(reached)==2
 clusters.append(dict(net=net or 'NC',pins=pins))
print('checked',len(seen),'tracks,',len(pts),'pads,',len(holes)-len(pts),'vias;',len(clusters),'connected groups before pours');print([c for c in clusters if c['net']=='GND'])
(root/'checks/cam_graph.json').write_text(json.dumps(dict(cam_sha256=audit['cam']['sha256'],tracks=len(seen),pads=len(pts),vias=len(holes)-len(pts),before_pour=clusters),indent=2))
