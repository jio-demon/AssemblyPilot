import json
import math

from pilot_cad import geometry, merge
from pilot_verify import verify


def occupied(poses):
    slots = {}
    duplicates = []
    for label, pose in poses.items():
        role, target = pose["role"], pose["target"]
        slot = {"base":"Base", "lid":"Cover"}.get(role)
        if role in ("screw","spacer") and target and target.startswith("H"):
            slot = ("Screw" if role=="screw" else "Spacer")+target[1:]
        if role in ("button","knob") and target:
            slot = ("key_" if role=="button" else "knob_")+target
        if slot:
            if slot in slots:
                duplicates.append(slot)
            slots[slot] = label
    return slots, duplicates


def inspect(data, params, groups, poses, report):
    slots, duplicates = occupied(poses)
    labels = {**{label:label for role,items in groups.items() if role not in ("board","mechanical") for label in items}, **slots}
    parts = {label:part for items in groups.values() for label,part in items.items()}
    board = data["board"]
    required = {"Base":"底壳","Cover":"顶盖"}
    review = ["同一位置存在多个导入件 · "+slot for slot in duplicates]
    def contact(first,second,message):
        if first in labels and second in labels:
            try:
                if parts[labels[first]].distance_to(parts[labels[second]])<=.05:
                    return
            except Exception:
                pass
            review.append(message)
    for index,hole in enumerate(board["holes"],1):
        for prefix,name in (("Spacer","隔柱"),("Screw","螺钉"),("Clamp","压柱"),("Nut","螺母"),("Washer","垫圈")):
            if prefix=="Clamp" and not params["through"] or prefix=="Nut" and not params["nuts"]:
                continue
            if prefix=="Washer" and (not params["washers"] or f"Screw{index}" in slots):
                continue
            slot = prefix+str(index)
            required[slot] = f"H{index} {name}"
            if slot in slots:
                box = parts[slots[slot]].bounding_box()
                if math.dist(list(box.center())[:2],hole["xy"])>.1:
                    review.append(f"H{index} {name}中心偏离孔位")
                if prefix=="Spacer" and (abs(box.min.Z)>.05 or abs(box.max.Z-params["stand"])>.05):
                    review.append(f"H{index} 隔柱未同时贴合底面与主板")
        contact("Base",f"Spacer{index}",f"H{index} 隔柱与底壳接触未证实")
        if params["through"]:
            contact("Cover",f"Clamp{index}",f"H{index} 压柱未贴合顶盖")
            contact(f"Washer{index}",f"Screw{index}",f"H{index} 螺钉未贴合垫圈")
        elif f"Screw{index}" in slots:
            review.append(f"H{index} · 导入螺钉的夹紧面和有效牙长需核对")
    if not board["holes"]:
        review.append("未找到板孔，需另核支撑与固定")
    if "Base" in labels and "Cover" in labels:
        base = parts[labels["Base"]].bounding_box()
        lid = parts[labels["Cover"]].bounding_box()
        if abs(base.max.Z-lid.min.Z)>.05:
            review.append("上下壳分界面高度不一致，检查闭合间隙或止口")
        if any(abs(first-second)>.1 for first,second in zip(
                [base.min.X,base.max.X,base.min.Y,base.max.Y],[lid.min.X,lid.max.X,lid.min.Y,lid.max.Y])):
            review.append("上盖与底壳的平面覆盖范围不一致")
        if not params["through"] or "Base" in slots or "Cover" in slots:
            review.append("上盖锁合及固定方式未证实")
    for ref,component in board["components"].items():
        spec = params["openings"].get(ref,{})
        if spec.get("face")=="internal":
            continue
        if ref.startswith(("J","USB","CN")) and (not spec or not labels.get("Cover" if spec.get("face")=="top" else "Base")):
            review.append(ref+" · 指定内部连接或提供接口开孔")
        if component["layer"]!=1:
            continue
        if ref.startswith(("SW","KEY","ENC")) or spec.get("type") in ("key","knob"):
            knob = ref.startswith("ENC") or spec.get("type")=="knob"
            slot = ("knob_" if knob else "key_")+ref
            required[slot] = ref+(" 旋钮" if knob else " 键帽")
            if slot in labels and "Cover" in labels:
                cap = parts[labels[slot]].bounding_box()
                if cap.max.Z<=parts[labels["Cover"]].bounding_box().max.Z+.05:
                    review.append(ref+" · 控件未露出顶盖")
                if not knob and (slot in slots or not spec.get("travel")):
                    review.append(ref+" · 按压行程与限位需实测")
                if not knob and slot not in slots:
                    switch = parts[ref].bounding_box()
                    offset = math.dist(list(cap.center())[:2],list(switch.center())[:2])
                    if offset>min(switch.size.X,switch.size.Y)/2 or cap.min.Z-switch.max.Z>spec.get("travel",.1)+1e-5:
                        review.append(ref+" · 压杆偏离开关或行程不足")
    if slots.keys() & {"Base","Cover"}:
        review.append("导入壳体未改孔，接口、锁合及内部止口需实物复核")
    if any(key.startswith("Screw") for key in labels) and not params["nuts"]:
        review.append("需核对底部螺纹或螺母固定方案")
    if any(pose["role"]=="other" for pose in poses.values()):
        review.append("有未识别的导入件，核对是否重复")
    missing = {slot:name for slot,name in required.items() if slot not in labels}
    return dict(missing=missing,review=review,slots=labels,required=len(required),
                covered=len(required)-len(missing),geometryClear=not(report["blocked"] or report["unchecked"]),
                release=False)


def kit_patch(data, params, poses, bounds):
    slots,_ = occupied(poses)
    holes = data["board"]["holes"]
    if not holes or any(pose["role"] in ("base","lid","screw") for pose in poses.values()):
        raise ValueError("贯穿锁盖需要板孔及可改孔的参数上下壳与螺钉，请改用原参数补齐")
    openings = {}
    for ref,component in data["board"]["components"].items():
        if component["layer"]!=1:
            continue
        spec = params["openings"].get(ref)
        if ref.startswith(("SW","KEY")) and "key_"+ref not in slots and (not spec or spec==dict(face="top",type="key")):
            openings[ref] = dict(face="top",type="key",width=12,travel=.5)
        if not spec and ref.startswith(("J","CN")) and "HDR" in (component.get("footprint") or "").upper():
            size = bounds[ref].size
            openings[ref] = dict(face="top",type="rect",width=size.X+3,height=size.Y+3,
                                 plugWidth=size.X+1.5,plugHeight=size.Y+1.5)
    return dict(through=True,nuts=True,washers=True,screw=2,shaftGap=.65,openings=openings)


def suggest_parts(space, previous, request):
    check = previous["report"]["integrity"]
    context = dict(missing=check["missing"], review=check["review"], occupied=check["slots"],
                   board=space.data["board"],openings=previous["params"]["openings"],request=request.get("text","")[:2000])
    instruction = """仅建议机械补件，不执行任何代码。只返回 JSON：summary 中文说明，parts 为 missing 中建议补齐的键名数组。
可选 openings 仅为未设置开孔的顶层 SW/KEY/ENC/J/CN/USB 位号设置顶面开孔，格式为 {"SW1":{"face":"top","type":"key","width":10,"travel":0.5}}。
按键用 key，编码器用 knob，接口用 rect 带 width 和 height。尺寸 mm。不得修改已有件、已有开孔或安全阈值。"""
    reply,mode = space.app.service.ask(instruction,json.dumps(context,ensure_ascii=False),space.app.cancel_check)
    parts = reply.get("parts")
    summary = reply.get("summary")
    openings = reply.get("openings",{})
    if (reply.keys()-{"summary","parts","openings"} or not isinstance(summary,str) or not 0<len(summary)<=2000
            or not isinstance(parts,list) or not all(isinstance(key,str) and key in check["missing"] for key in parts)
            or len(parts)!=len(set(parts)) or not isinstance(openings,dict) or len(openings)>24):
        raise ValueError("AI 补件建议无效或包含非缺失零件")
    for ref,spec in openings.items():
        kind = "key" if ref.startswith(("SW","KEY")) else "knob" if ref.startswith("ENC") else "rect"
        if (ref in context["openings"] or not ref.startswith(("SW","KEY","ENC","J","CN","USB"))
                or context["board"]["components"].get(ref,{}).get("layer")!=1 or not isinstance(spec,dict)
                or spec.get("face")!="top" or spec.get("type")!=kind or spec.keys()-{"face","type","width","height","travel"}):
            raise ValueError("AI 不能更改此开孔 · "+ref)
    if openings and "Cover" not in parts:
        raise ValueError("新增顶面开孔必须同时补齐顶盖")
    merge(space.data,previous["params"],{"openings":openings},space.state["locks"])
    return dict(base=previous["id"],parts=parts,openings=openings,summary=summary,mode=mode,
                model=space.app.service.public()["model"])


def combine(data,params,cache,mechanical,poses,selection):
    fit = {}
    groups,evidence,notes,tools = geometry(data,params,True,{},board_cache=cache,fit=fit)
    slots,duplicates = occupied(poses)
    if duplicates:
        raise ValueError("导入件重复占位 · "+", ".join(duplicates))
    skipped = set(slots)
    for slot in slots:
        if slot.startswith("Screw"):
            skipped.update(["Washer"+slot[5:],"Nut"+slot[5:]])
    for role,items in groups.items():
        if role!="board":
            groups[role] = {label:part for label,part in items.items() if label not in skipped and
                            (selection is None or label in selection)}
    groups = {role:items for role,items in groups.items() if items}
    groups["mechanical"] = mechanical
    generated = {label for role,items in groups.items() if role not in ("mechanical","board") for label in items}
    if selection is not None and set(selection)!=generated:
        raise ValueError("无法按参数生成选定补件，请检查控件空间和已占位置")
    tools = {name:tool for name,tool in tools.items() if (name.startswith("Driver") and "Screw"+name[6:] in generated) or
             (name.startswith("Plug_") and ("Cover" if params["openings"][name[5:]]["face"]=="top" else "Base") in generated)}
    def applicable(row):
        name,ref = row["name"],row["ref"]
        if name=="螺钉径向":
            return "Screw"+ref[1:] in generated
        if name=="控件径向":
            return "Cover" in generated and any(prefix+ref in generated for prefix in ("key_","knob_","light_"))
        if name=="插头与孔壁":
            return "Plug_"+ref in tools
        return ("Cover" if name=="上盖" else "Base") in generated
    fit["rows"] = [row for row in fit["rows"] if applicable(row)]
    if "Cover" not in generated:
        fit["vents"] = []
    if "Base" not in generated:
        fit["required"] = {}
    return groups,tools,fit,evidence,notes


def evaluate(data,params,cache,trial,mechanical,check):
    poses = trial["poses"]
    groups,tools,fit,evidence,notes = combine(data,params,cache,mechanical,poses,trial["selection"])
    plan = []
    def add(label,title,direction="+Z"):
        plan.append(dict(id=label,title=title,directions=[direction]))
    def phase(role,group=None):
        for label,pose in poses.items():
            if pose["role"]==role:
                add(label,"装入 "+label+" "+pose["mate"])
        for label in groups.get(group,{}):
            add(label,"装入 "+label,"-Z" if group=="nuts" else "+Z")
    phase("base","base")
    phase(None,"nuts")
    phase("spacer","supports")
    add("board","安放主板")
    if not params["through"]:
        phase("screw","fasteners")
    phase("bracket","brackets")
    phase("display")
    phase("other")
    phase("button","lid")
    phase("lid")
    phase("knob","knobs")
    if params["through"]:
        phase("screw","fasteners")
    travel = {"key_"+ref:spec["travel"] for ref,spec in params["openings"].items()
              if "travel" in spec and "key_"+ref in groups.get("lid",{})}
    report = verify(groups,tools,[],params["driver"],check,cache,evidence,trial=plan,travel=travel)
    for label,pose in poses.items():
        if pose["warning"]:
            report["issues"].append(dict(state="review",phase="配合依据",moving=label,fixed="基准",detail=pose["warning"]))
            report["unchecked"] += 1
            report["motions"] = []
    fit["rows"].extend(trial["radial"])
    fit["risks"] = sum(row["risk"] for row in fit["rows"])
    report["fit"] = fit
    notes.append("混合试装保留导入位姿；按键试压不含开关内部弹性。螺纹、压紧力、插头及行程均需实测。")
    return groups,report,evidence,notes
