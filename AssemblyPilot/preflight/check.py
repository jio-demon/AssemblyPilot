"""Read-only R0.1 design review. Vendor models are inputs, never production files."""
import hashlib
import json
import math
import sys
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


def route_trial(copper):
    changes={
        "ENC1.4":((85.4,34),(85.4,34)), "ENC1.5":((98.6,34),(98.6,34)),
        "GND/L2/22":((86.25,56.75),(86.25,34.85)), "GND/L2/22b":((86.25,34.85),(85.4,34)),
        "GND/L1/23":((85.4,34),(86.25,32.25)),
        "GND/L1/26":((92,28.25),(98.6,34)),
        "ENC_A/L2/87":((81.75,32.5),(83,32.5)), "ENC_A/L2/88":((83,32.5),(89,26.5)),
        "ENC_A/L2/88b":((89,26.5),(89.5,26.5)),
        "ENC_B/L2/96":((79.25,33.5),(82.65,33.5)), "ENC_B/L2/97":((82.65,33.5),(88.15,28)),
        "ENC_B/L2/98":((88.15,28),(93,28))
    }
    copper=copper+[dict(item,id=item["id"]+"b") for item in copper if item["id"]+"b" in changes]
    require(set(changes)<={item["id"] for item in copper},"布线版本已改变")
    trial=[dict(item,geometry=(*changes[item["id"]],item["geometry"][2]))
           if item["id"] in changes else item for item in copper]
    nearby=[]
    for first,second in combinations(trial,2):
        if first["id"] not in changes and second["id"] not in changes:
            continue
        if first["net"]==second["net"] or (None not in (first["layer"],second["layer"]) and first["layer"]!=second["layer"]):
            continue
        distance=round(gap(first,second),5)
        if distance<.35:
            nearby.append((distance,first["id"],second["id"]))
    return dict(endpoints_mm=changes,nearby_mm=sorted(nearby))


def routing():
    source = STAGE/"PanelR01/pcb/Panel.epcb2"
    board = read(STAGE/"board.json")
    previous = read(ROOT/"checks/board_check.json")
    for name,expected in previous["sha256"].items():
        require(digest(STAGE/name.replace("\\","/"))==expected, "工程已变更，需重新回读")
    capture = read(ROOT/"reports/capture.json")
    require(capture["drc"] is True and digest(ROOT/"reports/eda.step")==capture["step_hash"],"快照不一致")
    for name,expected in capture["source"].items():
        require(digest(STAGE/"PanelR01"/name)==expected,"回读版本不同")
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
    proposed={}
    for center in ((85.4,34),(98.6,34)):
        trial=dict(geometry=(center,center,1.85))
        proposed[str(center)]=min((round(gap(trial,item),5),item["id"])
                                  for item in copper if item["net"]!="GND")
    edge=min(min(px,py,board["width"]-px,board["height"]-py)-radius
             for item in copper for start,end,radius in [item["geometry"]] for px,py in [start,end])
    return dict(connected=len(sch_nets),nets=len(lengths),tracks=len(tracks),vias=len(vias),
                lengths_mm={key:round(value,3) for key,value in lengths.items()},
                via_by_net=Counter(item[0] for item in vias),pours=stats["POUR"],
                clearance_mm=minima,copper_edge_mm=round(edge,4),trial_gap_mm=proposed,
                source=digest(source),drc=capture["drc"],reroute_trial=route_trial(copper))


def slot_check():
    native=import_step(ROOT/"reports/eda.step")
    mouths=sorted(set((round(edge.arc_center.X,3),round(edge.arc_center.Y,3),round(edge.radius,3))
                      for edge in native.edges() if edge.geom_type==GeomType.CIRCLE and
                      edge.radius>.9 and edge.arc_center.X>80 and 30<edge.arc_center.Y<38))
    require(len(mouths)==4,"需要两个可识别的长圆孔")
    width=2*mouths[0][2]
    length=round(width+mouths[1][1]-mouths[0][1],3)
    pitch=round(mouths[-1][0]-mouths[0][0],3)
    return dict(arcs=mouths,pitch_mm=pitch,target_pitch_mm=13.2,delta_per_side_mm=round((13.2-pitch)/2,3),
                width_mm=width,length_mm=length,ratio=round(length/width,3))


def common(first,second):
    shared=BRepAlgoAPI_Common(first.wrapped,second.wrapped)
    require(shared.IsDone() and not shared.Shape().IsNull(),"实体求交失败")
    properties=GProp_GProps()
    BRepGProp.VolumeProperties_s(shared.Shape(),properties,True)
    return round(properties.Mass(),5)


def bounds(shape):
    box=shape.bounding_box()
    return [[round(value,4) for value in point] for point in (box.min,box.max)]


def cad(cache):
    hashes={name:digest(cache/name) for name in ("lcd.stp","xiao.step")}
    require(hashes=={"lcd.stp":"74b8f0886dcf630470dc995664fc16df91dd0f4fc0023dfb9963d9b82c2de55e",
                     "xiao.step":"870ad45c7af5d92324cec4c6ae65fbf86e3b049d5a97ab9ffd9039ebd73455dd"},
            "厂家模型有变化，请重新确认基准与朝向")
    tray=import_step(STEP/"06_carrier_C2.step")
    cover=import_step(STEP/"07_cover.step")
    lcd=import_step(cache/"lcd.stp")
    base=lcd.children[0].children[0].bounding_box()
    place=Pos(40-base.center().X,33-base.center().Y,20.4-base.min.Z)
    connector=next(child for child in lcd.children if child.label.startswith("HP2_"))
    plug=place*connector
    values=[]
    for child in lcd.children:
        fitted=place*child
        values.append(dict(name=child.label,xyz_mm=bounds(fitted),tray_mm3=common(fitted,tray)))
    pocket=Pos(58.8,33,19.5)*Box(10,21,5)
    relief=Pos(40.2,32.8,19.5)*Box(5,12,5)
    trial=tray.cut(pocket,relief)
    require(trial.is_valid and len(trial.solids())==1,"试切后支架断开")
    moved=Pos(40,33,0)*Rot(0,0,180)*Pos(-40,-33,0)*plug
    controller=import_step(cache/"xiao.step")
    module=max(controller.solids(),key=lambda solid:solid.volume)
    pads=[edge.arc_center for edge in module.edges() if edge.geom_type==GeomType.CIRCLE
          and abs(edge.radius-.375)<.001 and edge.arc_center.Y<0]
    middle=lambda values:(min(values)+max(values))/2
    origin=Pos(-middle([point.X for point in pads]),-module.bounding_box().min.Y,
               -middle([point.Z for point in pads]))
    located=Pos(82,55.5,10.1)*Rot(0,0,90)*Rot(90,0,0)*origin*controller
    return dict(vendor_hash=hashes,lcd=values,connector_rotated_180_mm3=common(moved,tray),
                trial_connector_mm3=common(plug,trial),trial_back_mm3=common(place*lcd.children[0],trial),
                xiao_mm=bounds(located),xiao_cover_mm3=common(located,cover),
                usb_recess_mm=round(cover.bounding_box().max.Y-located.bounding_box().max.Y,3),
                local_hash={name:digest(STEP/name) for name in ("06_carrier_C2.step","07_cover.step")})


if __name__=="__main__":
    report=dict(revision="R0.1",release=False,pcb=routing(),encoder=slot_check())
    if len(sys.argv)>1:
        report["models"]=cad(Path(sys.argv[1]))
    print(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
