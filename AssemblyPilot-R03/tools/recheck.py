"""Read-only R0.3 design review. Vendor models are inputs, never production files."""
import hashlib
import json
import math
import sys, re, zipfile
from copper import check_planes
from collections import Counter
from itertools import combinations
from pathlib import Path

from build123d import Box, GeomType, Pos, Rot, import_step
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STAGE = ROOT / "stage0"
STEP = STAGE / "STEP"


def read(file):
    return json.loads(file.read_text(encoding="utf-8"))


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def require(condition, why):
    if not condition:
        raise ValueError(why)


def point_gap(point, start, end):
    delta = [last-first for first,last in zip(start,end)]
    norm = sum(value**2 for value in delta)
    if not norm:
        return math.dist(point,start)
    amount = sum((value-first)*step for value,first,step in zip(point,start,delta))/norm
    return math.dist(point,[first+max(0,min(1,amount))*step for first,step in zip(start,delta)])


def cross(start,end,point):
    return (end[0]-start[0])*(point[1]-start[1])-(end[1]-start[1])*(point[0]-start[0])


def gap(first,second):
    start,end,radius = first["geometry"]
    left,right,other = second["geometry"]
    if cross(start,end,left)*cross(start,end,right)<0 and cross(left,right,start)*cross(left,right,end)<0:
        return -radius-other
    return min(point_gap(left,start,end),point_gap(right,start,end),
               point_gap(start,left,right),point_gap(end,left,right))-radius-other


def routing():
    source = STAGE/"PanelR03/pcb/Panel.epcb2"
    board = read(STAGE/"board.json")
    previous = read(ROOT/"checks/board_check.json")
    for name,expected in previous["sha256"].items():
        require(digest(STAGE/name.replace("\\","/"))==expected, "工程已变更，需重新回读")
    capture = read(ROOT/"reports/capture.json")
    require(capture["drc"] is True and digest(ROOT/"reports/eda.step")==capture["step_hash"],"快照不一致")
    for name,expected in capture["source"].items():
        require(digest(STAGE/"PanelR03"/name)==expected,"回读版本不同")
    pcb = json.loads(read(ROOT/"checks/pcb-net.json"))
    pcb_nets = {(item["props"]["Designator"],pin):entry["net"]
                for item in pcb["components"].values() for pin,entry in item["pinInfoMap"].items()}
    sch_nets = {}
    for group in read(ROOT/"checks/sch-net.json").split("(")[1:]:
        lines = group.strip().splitlines()
        for line in lines[1:]:
            if line.startswith(")"):
                break
            if line.strip():
                sch_nets[tuple(line.split()[0].split("-"))]=lines[0].strip()
    require(sch_nets=={key:net for key,net in pcb_nets.items() if net},"原理图网络不一致")
    copper, tracks, vias = [], [], []
    stats = Counter()
    active = False
    for line in source.read_text(encoding="utf8").splitlines():
        head,body = map(json.loads,line.removesuffix("|").split("||",1))
        kind = head["type"]
        if kind=="DOCHEAD":
            active = body["docType"]=="PCB" and body["uuid"]==capture["uuid"]
        if not active:
            continue
        stats[kind]+=1
        if kind=="LINE":
            coords = [round(body[key]*.0254,5) for key in ("startX","startY","endX","endY","width")]
            tracks.append([body["netName"],body["layerId"]-1,*coords])
        if kind=="VIA":
            require(abs(body["holeDiameter"]*.0254-.35)<.001 and abs(body["viaDiameter"]*.0254-.8)<.001,"过孔规格改变")
            vias.append([body["netName"],round(body["centerX"]*.0254,5),round(body["centerY"]*.0254,5)])
    require(tracks==board["traces"] and vias==board["vias"], "布线中间表已过期")
    lengths=Counter()
    for index,(net,layer,left,bottom,right,top,width) in enumerate(tracks,1):
        lengths[net]+=math.hypot(right-left,top-bottom)
        copper.append(dict(id=f"{net}/L{layer+1}/{index}", net=net, layer=layer,
                           geometry=((left,bottom),(right,top),width/2),kind="track"))
    for index,(net,left,bottom) in enumerate(vias,1):
        copper.append(dict(id=f"{net}/via{index}",net=net,layer=None,
                           geometry=((left,bottom),(left,bottom),.4),kind="via"))
    for ref,component in board["parts"].items():
        for pin in component["pins"]:
            require(pcb_nets[ref,pin["num"]]==pin["net"],"焊盘网络不一致")
            point = (round(component["x"]+pin["x"],5),round(component["y"]+pin["y"],5))
            copper.append(dict(id=ref+"."+pin["num"],net=pin["net"],layer=None,
                               geometry=(point,point,pin["od"]/2),kind="pad"))
    minima={}
    for first,second in combinations(copper,2):
        if first["net"] and first["net"]==second["net"]:
            continue
        if None not in (first["layer"],second["layer"]) and first["layer"]!=second["layer"]:
            continue
        key = "/".join(sorted((first["kind"],second["kind"])))
        distance=round(gap(first,second),5)
        if key not in minima or distance<minima[key][0]:
            minima[key]=[distance,first["id"],second["id"]]
    edge=min(min(px,py,board["width"]-px,board["height"]-py)-radius
             for item in copper for start,end,radius in [item["geometry"]] for px,py in [start,end])
    return dict(connected=len(sch_nets),nets=len(lengths),tracks=len(tracks),vias=len(vias),
                lengths_mm={key:round(value,3) for key,value in lengths.items()},
                via_by_net=Counter(item[0] for item in vias),pours=stats["POUR"],
                clearance_mm=minima,copper_edge_mm=round(edge,4),
                source=digest(source),drc=capture["drc"])


def slot_check():
    native=import_step(ROOT/"reports/eda.step")
    mouths=sorted(set((round(edge.arc_center.X,3),round(edge.arc_center.Y,3),round(edge.radius,3))
                      for edge in native.edges() if edge.geom_type==GeomType.CIRCLE and
                      edge.radius>.9 and edge.arc_center.X>80 and 30<edge.arc_center.Y<38))
    require(len(mouths)==4,"需要两个可识别的长圆孔")
    width=2*mouths[0][2]
    length=round(width+mouths[1][1]-mouths[0][1],3)
    pitch=round(mouths[-1][0]-mouths[0][0],3)
    # Sensitivity check for the drawing's minimum rectangle, not a measured tab.
    corner_margin=width/2-math.hypot(.9,max(0,1.3-(length-width)/2))
    return dict(arcs=mouths,pitch_mm=pitch,target_pitch_mm=13.2,delta_per_side_mm=round((13.2-pitch)/2,3),
                width_mm=width,length_mm=length,ratio=round(length/width,3),
                nominal_1p8_by_2p6_corner_margin_mm=round(corner_margin,6))


def common(first,second):
    shared=BRepAlgoAPI_Common(first.wrapped,second.wrapped)
    require(shared.IsDone() and not shared.Shape().IsNull(),"实体求交失败")
    properties=GProp_GProps()
    BRepGProp.VolumeProperties_s(shared.Shape(),properties,True)
    return round(properties.Mass(),5)


def bounds(shape):
    box=shape.bounding_box()
    return [[round(value,4) for value in point] for point in (box.min,box.max)]


def cam():
    board=read(STAGE/'board.json')
    file=ROOT/'checks/PanelR03-CAM-review.zip'
    with zipfile.ZipFile(file) as archive:
        require(archive.testzip() is None,'CAM 压缩包校验失败')
        def drill(label):
            text=archive.read(f'Drill_{label}.DRL').decode('ascii')
            require('METRIC,LZ' in text and 'G90' in text,'钻孔单位或模式错误')
            tools=dict(re.findall(r'^(T\d+)C([\d.]+)$',text,re.M))
            hits=[]
            for line in text.splitlines():
                if line in tools:
                    d=float(tools[line])
                if line.startswith('X'):
                    hits.append((d,*map(float,re.findall(r'[XY]([\d.]+)',line))))
            return sorted(hits)
        vias=sorted((.35,x,y) for _,x,y in board['vias'])
        pads=[(p['d'],round(c['x']+p['x'],4),round(c['y']+p['y'],4))
              for c in board['parts'].values() for p in c['pins'] if not p['name'].startswith('MP')]
        slots=[(2.2,x,35.2,x,32.8) for x in (85.4,98.6)]
        holes=sorted((2.9,x,y) for x,y in board['holes'].values())
        require(drill('PTH_Through')==sorted(vias+pads+slots),'金属孔表不符')
        require(drill('PTH_Through_Via')==vias,'过孔文件不符')
        require(drill('NPTH_Through')==holes,'非金属孔不符')
        regions=check_planes(archive,board)
    return dict(sha256=digest(file),slots=slots,round_pads=len(pads),vias_repeated=len(vias),
                npth=len(holes),gerber_regions=regions)


def cad():
    tray=import_step(STEP/'06_carrier_C2.step')
    cover=import_step(STEP/'07_cover.step')
    board=import_step(STEP/'02_pcba_proxy.step')
    screen=import_step(STEP/'05_display_proxy.step')
    socket=next(c for c in board.children if c.label=='J1')
    require(tray.is_valid and len(tray.solids())==1,'支架无效')
    for a,b in [(screen,tray),(screen,cover),(screen,board),(board,cover)]:require(abs(common(a,b))<1e-5,'名义装配有穿透')
    return dict(scope='dimensioned envelopes, not vendor STEP',socket_tray_distance_mm=round(socket.distance_to(tray),4),
                local_hash={name:digest(STEP/name) for name in ('06_carrier_C2.step','07_cover.step','05_display_proxy.step','PanelR03_C2.step','02_pcba_proxy.step','08_controls.step')})

def net_reference():
    # Independently keyed by signal and physical position. Ignore names from the generator.
    expected={'LCD_CS':'U1.1 J1.7 R4.1','ENC_A':'U1.2 ENC1.1 R1.1','ENC_B':'U1.3 ENC1.3 R2.1','KEY':'U1.4 SW1.1 SW1.2 R3.1',
       'SDA':'U1.5 J2.2 R5.1','SCL':'U1.6 J2.4 R6.1','LCD_DC':'U1.7 J1.6','LCD_RST':'U1.8 J1.5 R9.1','SCLK':'U1.9 J1.3 R7.1',
       'MOSI':'U1.11 J1.4','LCD_BL':'R8.1 J1.8','':'U1.10 U1.14 J1.9',
       '3V3':'U1.12 J1.2 J1.10 J2.1 C1.1 C2.1 C3.1 R1.2 R2.2 R3.2 R4.2 R5.2 R6.2 R7.2 R8.2 R9.2',
       'GND':'U1.13 J1.1 J2.3 ENC1.2 ENC1.4 ENC1.5 SW1.3 SW1.4 C1.2 C2.2 C3.2'}
    target={k:n for n,pins in expected.items() for k in pins.split()}
    pcb=json.loads(read(ROOT/'checks/pcb-net.json'))
    observed={c['props']['Designator']+'.'+k:v['net'] for c in pcb['components'].values() for k,v in c['pinInfoMap'].items()}
    require(observed==target,'独立接线检查失败')
    board=read(STAGE/'board.json')['parts']
    for name,grid in [('U1',[(74.38,64.12-2.54*i) for i in range(7)]+[(89.62,48.88+2.54*i) for i in range(7)]),('J1',[(65.5,44.43-2.54*i) for i in range(10)]),('J2',[(32.19+2.54*i,5.5) for i in range(4)])]:
        c=board[name]
        for a in c['pins']:require(math.dist(grid[int(a['num'])-1],(c['x']+a['x'],c['y']+a['y']))<.0001,'方向或供电引脚错误')
    return expected

if __name__=='__main__':
    report=dict(revision='R0.3',release=False,pcb=routing(),encoder=slot_check(),cam=cam())
    pcb=report['pcb']
    require([list(row) for row in report['encoder']['arcs']]==read(ROOT/'checks/board_check.json')['slot_arc_centers_and_radius'],
            'EDA 两次导出的槽位不一致')
    require(pcb['pours']==2 and all(k not in pcb['via_by_net'] for k in ['SCLK','MOSI']),'覆铜或 SPI 已变化')
    require(all(l==0 for n,l,*_ in read(STAGE/'board.json')['traces'] if n in ['SCLK','MOSI']),'SPI 已换层')
    print(pcb,report['cam'],flush=True)
    report['models']=cad()
    report['independent_netlist']=net_reference()
    slot=report['encoder']; require(slot['pitch_mm']==13.2 and slot['length_mm']==4.6 and slot['width_mm']==2.2,'槽规格改变')
    slot['example_margin_mm']=round(1.06-math.hypot(1,.2),5)
    slot['scenario']='1.8x2.6 target, -0.08 tool diameter and +/-0.10 XY; illustrative only'
    require(slot['example_margin_mm']>0,'槽裕量不足')
    print(report['models'])
    (ROOT/'checks/recheck.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')


