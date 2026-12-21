"""Panel R0.1. Coordinates in mm from PCB lower left, +Y toward USB."""
import json, math, csv, heapq, itertools
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'stage0'
W,H=110,66
holes={'H1':(5,5),'H2':(105,5),'H3':(5,33),'H4':(5,61),'H5':(105,61)}
parts={}
def part(ref,name,x,y,w,h,z,pins):
    parts[ref]=dict(name=name,x=x,y=y,w=w,h=h,z=z,pins=[
      dict(num=str(i),name=v[0],net=v[1],x=round(v[2],4),y=round(v[3],4),d=v[4] if len(v)>4 else 1.05,od=v[5] if len(v)>5 else 1.75)
      for i,v in enumerate(pins,1)])
# USB faces +Y. 1..7 from USB down, 8..14 back up.
nets=['ENC_A','ENC_B','','KEY','SDA','SCL','LCD_DC','LCD_RST','SCLK','LCD_CS','MOSI','3V3','GND','']
part('U1','XIAO-ESP32S3',82,55.5,17.8,21,9,[(s,nets[i],-7.62 if i<7 else 7.62,(3-i if i<7 else i-10)*2.54) for i,s in enumerate('D0 D1 D2 D3 D4 D5 D6 D7 D8 D9 D10 3V3 GND VBUS'.split())])
# Panel harness; main board side is 2.54 mm, not a PH receptacle.
part('J1','TFT_SPI_1x08',52,55,20.32,2.54,10,[(s,n,(i-3.5)*2.54,0) for i,(s,n) in enumerate(zip('VCC GND DIN CLK CS DC RST BL'.split(),'3V3 GND MOSI SCLK LCD_CS LCD_DC LCD_RST 3V3'.split()))])
part('J2','SHT40_1x04',66,9,10.16,2.54,9,[(s,s,(i-1.5)*2.54,0) for i,s in enumerate(['GND','3V3','SDA','SCL'])])
part('ENC1','PEC11R-4xxxF-N',92,34,13.2,16,26.5,[('A','ENC_A',-2.5,-7.5),('COM','GND',0,-7.5),('B','ENC_B',2.5,-7.5),('MP1','GND',-5.7,0,2.7,3.7),('MP2','GND',5.7,0,2.7,3.7)])
part('SW1','TACT_6x6',92,13,7.6,6,5,[('K1','KEY',-3.25,2.25,1.1,2),('K2','KEY',3.25,2.25,1.1,2),('C1','GND',-3.25,-2.25,1.1,2),('C2','GND',3.25,-2.25,1.1,2)])
for i,s in enumerate(['ENC_A','ENC_B','KEY']):
    part('R'+str(i+1),'10K_AXIAL',79,39-i*4,9.5,2.5,3,[('1',s,-3.81,0,.9,1.6),('2','3V3',3.81,0,.9,1.6)])
part('C1','100n_X7R',44.38,59,5,2.5,6,[('1','3V3',-1.27,0,.8,1.5),('2','GND',1.27,0,.8,1.5)])
part('C2','10u_10V',54,60,5,5,8,[('+','3V3',-1,0,.8,1.5),('-','GND',1,0,.8,1.5)])
pads=[(pin['net'],p['x']+pin['x'],p['y']+pin['y'],pin['od']/2,r,pin['num']) for r,p in parts.items() for pin in p['pins']]
def route():
    # 2-layer routing. Through-hole pads are free layer transitions.
    scale=4;N=int(W*scale)+1;M=int(H*scale)+1
    tracks=[];vias=[]
    def mask(a,x,y,r):
        i,j=round(x*scale),round(y*scale);k=math.ceil(r*scale)+1
        lo,hi=max(0,i-k),min(i+k+1,N);bot,top=max(0,j-k),min(j+k+1,M)
        u,v=np.ogrid[lo:hi,bot:top]
        a[...,lo:hi,bot:top]|=(u/scale-x)**2+(v/scale-y)**2<r*r
    def link(net,start,end,width):
        block=np.zeros((2,N,M),bool);via=np.zeros((N,M),bool)
        for x,y in holes.values():
            mask(block,x,y,3.65);mask(via,x,y,4)
        for n,x,y,r,*_ in pads:
            if net!=n:mask(block,x,y,r+width/2+.30)
            mask(via,x,y,r+.78)
        for n,x,y in vias:
            if n!=net:mask(block,x,y,.4+width/2+.31)
            mask(via,x,y,1.15)
        for n,l,x,y,a,b,w in tracks:
            if n==net:continue
            k=int(math.hypot(a-x,b-y)*5)+1
            for j in range(k+1):
                u=x+(a-x)*j/k;v=y+(b-y)*j/k
                mask(block[l],u,v,w/2+width/2+.3);mask(via,u,v,w/2+.76)
        (x0,y0),(x1,y1)=[tuple(round(q*scale) for q in point) for point in (start,end)]
        moves=[(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1)]
        prev={};cost={};q=[]
        def push(x,y,z,v,org):
            t=x,y,z
            if v>=cost.get(t,1e9):return
            cost[t]=v;prev[t]=org
            a,b=abs(x1-x),abs(y1-y)
            heapq.heappush(q,(v+10*max(a,b)+4*min(a,b),v,t))
        for z in [0,1]:push(x0,y0,z,0,None)
        while q:
            _,g,t=heapq.heappop(q);x,y,z=t
            if g!=cost[t]:continue
            if (x,y)==(x1,y1):break
            for dx,dy in moves:
                i,j=x+dx,y+dy
                if not(5<i<N-5 and 5<j<M-5) or block[z,i,j]:continue
                bend=0 if prev[t] in (None,(x-dx,y-dy,z)) else 16
                push(i,j,z,g+(14 if dx*dy else 10)+bend,t)
            if not via[x,y]:push(x,y,1-z,g+450,t)
        else:raise RuntimeError((net,start,end))
        seq=[]
        while t!=None:seq.append(t);t=prev[t]
        seq.reverse();corners=[seq[0]]
        for a,b,c in zip(seq,seq[1:],seq[2:]):
            if any(a[i]+c[i]!=2*b[i] for i in range(3)):corners.append(b)
        corners.append(seq[-1])
        for i,(a,b) in enumerate(zip(corners,corners[1:])):
            x,y,l=a;u,v,m=b
            if l!=m:vias.append((net,x/scale,y/scale));continue
            tracks.append((net,l,*(start if i==0 else (x/scale,y/scale)),*(end if i==len(corners)-2 else (u/scale,v/scale)),width))
    for net in ['3V3','GND','SCLK','MOSI','LCD_CS','LCD_DC','LCD_RST','SDA','SCL','ENC_A','ENC_B','KEY']:
        pts=[(round(x,4),round(y,4)) for n,x,y,*_ in pads if n==net];tree=[pts.pop(0)]
        while pts:
            _,a,b=min((math.dist(a,b),a,b) for a in tree for b in pts)
            link(net,a,b,.45 if net in ('3V3','GND') else .24)
            tree.append(b);pts.remove(b)
    return tracks,vias
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    (ROOT/'checks').mkdir(exist_ok=True)
    traces,vias=route()
    (OUT/'board.json').write_text(json.dumps(dict(width=W,height=H,thickness=1.6,holes=holes,parts=parts,traces=traces,vias=vias),indent=2))
    with (OUT/'pinout.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['Ref','Part','Pin','Signal','Net','X_mm','Y_mm','Drill_mm'])
        for r,p in parts.items():
            for a in p['pins']:w.writerow([r,p['name'],a['num'],a['name'],a['net'] or 'NC',round(p['x']+a['x'],3),round(p['y']+a['y'],3),'1.90 x 2.70 slot' if a['name'].startswith('MP') else a['d']])
    print(len(parts),len(pads),len(traces),len(vias))
