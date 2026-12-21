from board import OUT,ROOT,parts,holes,pads
from html import escape
import json,zipfile
from copper import planes
b=json.loads((OUT/'board.json').read_text())
geom=json.loads((ROOT/'checks/geometry.json').read_text())['witness_mm3']
svg=[]
def put(s):svg.append(s)
put('<rect x="0" y="0" width="110" height="66" fill="#135f59" stroke="#104641" stroke-width=".35"/>')
with zipfile.ZipFile(ROOT/'checks/PanelR02-CAM-review.zip') as archive:
 for i,(_,regions) in enumerate(planes(archive)):
    for ring in regions:
        points=' '.join(f'{x},{y}' for x,y in ring)
        put(f'<g class="L{i}"><polygon class="plane" points="{points}" fill-rule="evenodd" fill="{["#ffb557","#64bcff"][i]}" opacity=".26"/></g>')
for layer,col in [(1,'#8bbce5'),(0,'#efb36e')]:
 put(f'<g class="copper L{layer}" fill="none" stroke="{col}" stroke-linecap="round">')
 for n,l,x,y,u,v,w in b['traces']:
    if l==layer:put(f'<path stroke-width="{w}" d="M{x} {y}L{u} {v}"><title>{n}</title></path>')
 put('</g>')
for n,x,y in b['vias']:
 put(f'<circle cx="{x}" cy="{y}" r=".4" fill="#dda66c"/><circle cx="{x}" cy="{y}" r=".175" fill="#102d36"/>')
for r,p in parts.items():
 x=p['x'];y=p['y'];w=p['w'];h=p['h']
 put(f'<rect class="body" x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}" rx=".4" stroke="#dcfff4" stroke-width=".2" fill="#102e36" fill-opacity=".81"><title>{r} · {p["name"]}</title></rect>')
 for a in p['pins']:
    u,v=x+a['x'],y+a['y'];od=a['od']
    put(f'<circle cx="{u}" cy="{v}" r="{od/2}" fill="#fbc882"><title>{r}.{a["num"]} / {a["net"] or "NC"}</title></circle>')
    if a['name'].startswith('MP'):put(f'<rect x="{u-.95}" y="{v-1.95}" height="3.9" width="1.9" rx=".95" fill="#11323a"/>')
    else:put(f'<circle cx="{u}" cy="{v}" r="{a["d"]/2}" fill="#11323a"/>')
 tx,ty={'J1':(52,51.5),'J2':(66,5.5),'ENC1':(92,38),'C1':(38,59),'C2':(54,64.6)}.get(r,(x,y))
 put(f'<text class="label" transform="translate({tx},{ty}) scale(1 -1)">{r}</text>')
for r,(x,y) in holes.items():
 put(f'<circle cx="{x}" cy="{y}" r="3.1" stroke="#d7ead6" stroke-width=".25" fill="none"/><circle cx="{x}" cy="{y}" r="1.45" fill="#e9eff0"/><text class="label" transform="translate({x+(6 if x==5 else -6)},{y}) scale(1 -1)">{r}</text>')
out=(ROOT/'tools/view.tpl').read_text(encoding='utf8').replace('@BOARD@',''.join(svg)).replace('@DATA@',json.dumps(geom))
(OUT/'review.html').write_text(out,encoding='utf8')
