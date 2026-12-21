"""Panel R0.3. Coordinates in mm from PCB lower left, +Y toward USB."""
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
# Physical order verified against Seeed XIAO ESP32-C3 v1.3 both 1x7 headers.
U=[('D0_IO2','LCD_CS'),('D1_IO3','ENC_A'),('D2_IO4','ENC_B'),('D3_IO5','KEY'),('D4_IO6','SDA'),('D5_IO7','SCL'),('D6_TX21','LCD_DC'),('D7_RX20','LCD_RST'),('D8_IO8','SCLK'),('D9_BOOT9',''),('D10_IO10','MOSI'),('3V3','3V3'),('GND','GND'),('VUSB','')]
part('U1','XIAO-ESP32-C3',82,56.5,17.8,21,9,[(s,n,-7.62 if i<7 else 7.62,(3-i if i<7 else i-10)*2.54,1.05,1.7) for i,(s,n) in enumerate(U)])
# Display front view rotated CW, CN1 at +X; CN2 vacant.
part('J1','KH-2.54FH-1X10P-H8.5',65.5,33,2.65,26.1,8.5,[(s,n,0,(4.5-i)*2.54,1.02,1.7) for i,(s,n) in enumerate(zip('GND VCC CLK SDA RES DC CS1 BLA FSO FCS'.split(),['GND','3V3','SCLK','MOSI','LCD_RST','LCD_DC','LCD_CS','LCD_BL','','3V3']))])
part('J2','AM2320',36,5.5,12.2,6.4,16,[(s,n,(i-1.5)*2.54,0,.95,1.7) for i,(s,n) in enumerate(zip('VDD SDA GND SCL'.split(),'3V3 SDA GND SCL'.split()))])
part('ENC1','PEC11R-4220F-N0024',92,34,14.6,16,26.5,[('A','ENC_A',-2.5,-7.5,1.05,1.75),('COM','GND',0,-7.5,1.05,1.75),('B','ENC_B',2.5,-7.5,1.05,1.75),('MP1','GND',-6.6,0,4.6,5.6),('MP2','GND',6.6,0,4.6,5.6)])
part('SW1','B3F-1020',92,13,7.6,6,5,[('K1','KEY',-3.25,2.25,1.0,2),('K2','KEY',3.25,2.25,1.0,2),('C1','GND',-3.25,-2.25,1.0,2),('C2','GND',3.25,-2.25,1.0,2)])
for i,(n,x,y,value,pitch) in enumerate([('ENC_A',76,39,'10K',7.62),('ENC_B',76,35,'10K',7.62),('KEY',76,31,'2K7',10.16),('LCD_CS',64,60,'10K',7.62),('SDA',50,6,'4K7',10.16),('SCL',50,10,'4K7',10.16),('SCLK',55,39.35,'10K',7.62),('LCD_BL',74,22,'15R',10.16),('LCD_RST',74,26,'10K',7.62)],1):
    part('R'+str(i),value+'_AXIAL',x,y,pitch+1.8,2.6,3,[('1',n,-pitch/2,0,.9,1.6),('2','3V3',pitch/2,0,.9,1.6)])
part('C1','100n_X7R',65,48,5,2.5,6,[('1','3V3',-1.25,0,.8,1.5),('2','GND',1.25,0,.8,1.5)])
part('C2','10u_35V',68,54,5,5,8,[('+','3V3',-1,0,.8,1.5),('-','GND',1,0,.8,1.5)])
part('C3','100n_X7R',29,10,5,2.5,6,[('1','3V3',-1.25,0,.8,1.5),('2','GND',1.25,0,.8,1.5)])
pads=[(pin['net'],p['x']+pin['x'],p['y']+pin['y'],pin['od']/2,r,pin['num']) for r,p in parts.items() for pin in p['pins']]
def route():
    # 2-layer routing. Through-hole pads are free layer transitions.
    scale=4;N=int(W*scale)+1;M=int(H*scale)+1
    tracks=[];vias=[]
    for signal,points in {
        'SCLK':[(89.62,51.42),(86,51.42),(84.73,50.15),(72.5,50.15),(69,46.65),(69,42.85),(65.5,39.35),(62,39.35),(59.5,41.85),(53.69,41.85),(51.19,39.35)],
        'MOSI':[(89.62,56.5),(91.75,54.37),(91.75,47.75),(90,46),(74.69,46),(65.5,36.81)]
    }.items():
        for start,end in zip(points,points[1:]):
            tracks.append((signal,0,*start,*end,.24))
    def mask(a,x,y,r):
        i,j=round(x*scale),round(y*scale);k=math.ceil(r*scale)+1
        lo,hi=max(0,i-k),min(i+k+1,N);bot,top=max(0,j-k),min(j+k+1,M)
        u,v=np.ogrid[lo:hi,bot:top]
        a[...,lo:hi,bot:top]|=(u/scale-x)**2+(v/scale-y)**2<r*r
    def link(net,start,end,width):
        block=np.zeros((2,N,M),bool);via=np.zeros((N,M),bool)
        reference=np.zeros((N,M),bool)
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
                if n in ('SCLK','MOSI') and net!='GND':
                    mask(reference,u,v,1.0)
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
                penalty=9 if z and reference[i,j] else 0
                push(i,j,z,g+(14 if dx*dy else 10)+bend+penalty,t)
            if not via[x,y]:push(x,y,1-z,g+370,t)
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
    for net in ['3V3','LCD_BL','KEY','ENC_A','ENC_B','SDA','SCL','LCD_CS','LCD_DC','LCD_RST','GND']:
        pts=[(round(x,4),round(y,4)) for n,x,y,*_ in pads if n==net];tree=[pts.pop(0)]
        while pts:
            _,a,b=min((math.dist(a,b),a,b) for a in tree for b in pts)
            link(net,a,b,.5 if net in ('3V3','GND') else .24)
            tree.append(b);pts.remove(b)
    unique={}
    for net,layer,x,y,u,v,width in tracks:
        endpoints={(x,y),(u,v)}
        for signal,side,left,bottom,right,top,_ in tracks:
            if signal!=net or layer!=side:continue
            for point in [(left,bottom),(right,top)]:
                if math.dist(point,(x,y))+math.dist(point,(u,v))<math.hypot(x-u,y-v)+1e-8:
                    endpoints.add(point)
        points=sorted(endpoints)
        for start,end in zip(points,points[1:]):
            unique[net,layer,start,end]=(net,layer,*start,*end,width)
    def clear(point):
        if any(math.dist(point,(px,py))<radius+.92 for _,px,py,radius,*_ in pads):return False
        if any(math.dist(point,(px,py))<1.5 for _,px,py in vias):return False
        for _,_,left,bottom,right,top,width in unique.values():
            dx,dy=right-left,top-bottom
            fraction=max(0,min(1,((point[0]-left)*dx+(point[1]-bottom)*dy)/(dx*dx+dy*dy)))
            if math.dist(point,(left+fraction*dx,bottom+fraction*dy))<.85+width/2:return False
        return True
    for center in [(62,38),(68,37),(72,46),(78,48),(84,52),(87,54),(94,51),(37,10),(46,16)]:
        grid=[(center[0]+dx/2,center[1]+dy/2) for dx in range(-5,6) for dy in range(-5,6)]
        stitch=next((point for point in sorted(grid,key=lambda point:math.dist(point,center)) if clear(point)),None)
        if stitch:vias.append(('GND',*stitch))
    return list(unique.values()),vias
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    (ROOT/'checks').mkdir(exist_ok=True)
    traces,vias=route()
    (OUT/'board.json').write_text(json.dumps(dict(width=W,height=H,thickness=1.6,holes=holes,parts=parts,traces=traces,vias=vias),indent=2))
    with (OUT/'pinout.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['Ref','Part','Pin','Signal','Net','X_mm','Y_mm','Drill_mm'])
        for r,p in parts.items():
            for a in p['pins']:w.writerow([r,p['name'],a['num'],a['name'],a['net'] or 'NC',round(p['x']+a['x'],3),round(p['y']+a['y'],3),'2.20 x 4.60 slot' if a['name'].startswith('MP') else a['d']])
    print(len(parts),len(pads),len(traces),len(vias))

