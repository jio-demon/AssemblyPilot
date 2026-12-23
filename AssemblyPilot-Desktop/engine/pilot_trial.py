from collections import Counter
import math
from time import monotonic

from analysis import read, save, signature
from board_model import outline
from pilot_parts import ROLES, load_shape, recognize, rounded, validate
from pilot_verify import verify


ORDER = ["base","spacer","board","screw","bracket","display","button","lid","knob","other"]
SIDES = ["+X","-X","+Y","-Y"]


def transform(shape, pose):
    from build123d import Pos, Rot
    tilt, flip, yaw = pose["angles"]
    rotation = Rot(0,0,yaw)*Rot(flip,0,0)*Rot(0,tilt,0)
    return Pos(*pose["translation"])*rotation*shape


def rebuild(root, batch, poses):
    shapes = load_batch(root,batch)
    return {label:transform(shape,poses[label]) for label,shape in shapes.items()}


def load_batch(root,batch,check=lambda:None,progress=lambda text:None):
    unique,shapes = {},{}
    for item in batch:
        check()
        key = (item["sha"],item["format"])
        if key not in unique:
            progress("加载试装实体 · "+item["name"])
            unique[key] = load_shape(root,item)
        shapes[item["id"]] = unique[key]
    return shapes


def upright(info, role):
    axes = Counter(item["axis"] for item in info["axes"])
    if role in ("spacer","screw","knob","button") and axes:
        axis = axes.most_common(1)[0][0]
    elif role in ("base","lid","display","bracket"):
        axis = info["size"].index(min(info["size"]))
        if axes and role=="bracket":
            axis = axes.most_common(1)[0][0]
    else:
        axis = 2
    angles = [[-90,0],[0,90],[0,0]][axis]
    surfaces = [face for face in info["planes"] if abs(face["normal"][axis])>.999 and
                info["low"][axis]+.01<face["center"][axis]<info["high"][axis]-.01]
    reverse = role=="base" and surfaces and surfaces[0]["normal"][axis]<0
    if role in ("screw","button"):
        cylinders = [item for item in info["axes"] if not item["inner"] and item["axis"]==axis]
        if cylinders:
            reverse = min(cylinders,key=lambda item:item["diameter"])["center"][axis] > (info["low"][axis]+info["high"][axis])/2
    return axis, angles[0], angles[1]+(180 if reverse else 0)


def frame(info, role, spec, yaw):
    from build123d import Rot, Pos
    axis,tilt,flip = upright(info,role)
    flip += 180 if spec.get("flip") else 0
    rotation = Rot(0,0,yaw)*Rot(flip,0,0)*Rot(0,tilt,0)

    def turn(point):
        return rounded((rotation*Pos(*point)).position)

    first,second = turn(info["low"]),turn(info["high"])
    low,high = [min(pair) for pair in zip(first,second)],[max(pair) for pair in zip(first,second)]
    center = [(start+end)/2 for start,end in zip(low,high)]
    axes = [dict(item,center=turn(item["center"])) for item in info["axes"] if item["axis"]==axis]
    floors = [turn(face["center"])[2] for face in info["planes"] if turn(face["normal"])[2]>.999
              and low[2]+.01<turn(face["center"])[2]<high[2]-.01]
    return dict(angles=[tilt,flip,yaw],low=low,high=high,center=center,axes=axes,floors=floors)


def align_pattern(axes, targets, center, target_center, required=None):
    default = [target-center_value for target,center_value in zip(target_center,center[:2])]
    best = (0,0.,default)
    anchors = [targets[required]] if required is not None else targets[:16]
    grid = {}
    for index,point in enumerate(targets):
        grid.setdefault(tuple(math.floor(coord/.12) for coord in point),[]).append(index)
    for axis in axes:
        for point in anchors:
            shift = [target-value for target,value in zip(point,axis["center"])]
            error = math.dist(shift,default)
            matches = set()
            for candidate in axes:
                moved = [coord+offset for coord,offset in zip(candidate["center"],shift)]
                col,row = (math.floor(coord/.12) for coord in moved)
                nearby = (index for horizontal in range(col-1,col+2) for vertical in range(row-1,row+2)
                          for index in grid.get((horizontal,vertical),[]) if index not in matches)
                match = next((index for index in nearby if math.dist(moved,targets[index])<.12),None)
                if match is not None:
                    matches.add(match)
            if required is not None and required not in matches:
                continue
            if (len(matches),-error)>best[:2]:
                best = (len(matches),-error,shift)
    return best


def shaft_mate(entity, local):
    from build123d import GeomType
    from OCP.TopAbs import TopAbs_REVERSED
    openings = [axis for axis in local["axes"] if axis["inner"] and
                abs(axis["center"][2]-axis["height"]/2-local["low"][2])<.02]
    if not openings:
        return None
    top = entity.bounding_box().max.Z
    candidates = []
    for face in entity.faces():
        if face.geom_type!=GeomType.CYLINDER or face.wrapped.Orientation()==TopAbs_REVERSED:
            continue
        if abs(face.axis_of_rotation.direction.Z)<.99999:
            continue
        box = face.bounding_box()
        if abs(top-box.max.Z)>.05 or face.area < math.pi*face.radius*box.size.Z*.95:
            continue
        for hole in openings:
            gap = hole["diameter"]/2-face.radius
            depth = min(hole["height"],box.size.Z)-.1
            if 0<=gap<1 and depth>.1:
                center = list(face.axis_of_rotation.position)
                shift = [coord-origin for coord,origin in zip(center[:2],hole["center"])]
                candidates.append((gap,-depth,shift,top-depth-local["low"][2]))
    return min(candidates,default=None)


def position(item, spec, context, turn_index):
    role = spec["role"]
    board = context["board"]
    target = spec.get("target","")
    holes,center = context["holes"],context["center"]
    hole = context["hole_ids"].index(target) if target in context["hole_ids"] else None
    pattern = role in ("base","lid","bracket") and (not target or hole is not None)
    if target:
        if hole is not None:
            valid = pattern or role in ("spacer","screw")
        else:
            valid = role in ("button","knob","display","bracket") and board["components"].get(target,{}).get("layer")==1
        if not valid:
            raise ValueError(f'{item["id"]} · {ROLES[role]} 无法配合 {target}，请重新选择目标')
    desired = spec.get("yaw",0)
    rotations = [desired] if spec.get("fixedYaw") else [(desired+angle)%360 for angle in (0,90,180,270)]
    options = []
    for yaw in rotations:
        local = frame(item["features"],role,spec,yaw)
        axes = local["axes"]
        count,offset,shift = align_pattern([axis for axis in axes if axis["inner"]],holes,local["center"],center,hole) if pattern else (
            0,0,[coord-origin for coord,origin in zip(center,local["center"])])
        extent = [high-low for high,low in zip(local["high"],local["low"])]
        size_error = sum(abs(size-value) for size,value in zip(board["size"],extent)) if role in ("base","lid") else 0
        options.append(((count,offset-size_error),local,shift))
    options.sort(key=lambda choice:choice[0],reverse=True)
    viable = [option for option in options if option[0][0]==options[0][0][0]]
    (count,_),local,shift = viable[turn_index%len(viable)]
    low,high = local["low"],local["high"]
    axes = local["axes"]
    height = context["surface"]-low[2]
    mate, warning, radial = "板框居中", "", None
    if count:
        mate = f"{count} 组孔轴对齐"
    if pattern and hole is not None:
        if not count:
            raise ValueError(item["id"]+" 没有可对齐的安装孔")
        mate += " · 包含 "+target
    if role=="base":
        floor = local["floors"][0] if local["floors"] else high[2]
        height = -floor
        if count<2:
            warning = "底壳缺少双孔约束，需核对固定与定位"
        if not local["floors"]:
            warning = "未提取到内底面，暂按平台支承"
    elif role=="lid":
        height = context["rim"]-low[2]
        mate += " · 底面贴合壳口"
        if not context["base"] or count<2:
            warning = "盖体止口与锁合方式待确认"
    elif role in ("spacer","screw"):
        used = context["used"].setdefault(role,set())
        available = [index for index in range(len(holes)) if index not in used and
                     context["hole_ids"][index] not in context["reserved"][role]]
        if hole is not None:
            index = hole
            if index in used:
                raise ValueError(f'{item["id"]} · {target} 已有同类零件，请选择其他安装孔')
        elif available:
            index = available[turn_index%len(available)]
        else:
            index = None
        if index is not None:
            used.add(index)
            target = context["hole_ids"][index]
            shaft = [axis for axis in axes if axis["inner"]==(role=="spacer")]
            shaft = min(shaft,key=lambda axis:axis["diameter"],default=None)
            origin = shaft["center"] if shaft else local["center"]
            shift = [coord-value for coord,value in zip(holes[index],origin)]
            mate = target+" · "+("圆柱同轴" if shaft else "中心对孔")
            if not shaft:
                warning = "未找到同轴圆柱特征"
            if role=="screw" and shaft:
                height = context["surface"]-shaft["center"][2]-shaft["height"]/2
                gap = (board["holes"][index]["diameter"]-shaft["diameter"])/2
                radial = gap
                mate += f" · 径向 {gap:.3f} mm"
                if gap < context["budget"]:
                    warning = "螺杆与板孔径向余量不足"
        else:
            warning = "没有可分配的安装孔"
        if role=="spacer":
            height = context["stand"]-high[2]
            if abs(height+low[2])>.1:
                warning = "隔柱长度与支撑高度不一致"
    elif role in ("button","knob","display") or role=="bracket" and target and hole is None:
        prefixes = dict(button=("SW","KEY"),knob=("ENC","POT","RV"),display=("LCD","TFT","DISP"))
        used = context["used"].setdefault("controls",set())
        choices = [ref for ref,component in board["components"].items() if component["layer"]==1 and ref not in used
                   and ref.startswith(prefixes.get(role,())) and ref not in context["reserved"]["controls"]]
        if not target and choices:
            target = choices[turn_index%len(choices)]
        if target in board["components"] and board["components"][target]["layer"]==1:
            used.add(target)
            box = context["bounds"][target]
            origin = next((axis["center"] for axis in axes if axis["inner"]),local["center"]) if role=="knob" else local["center"]
            shift = [coord-value for coord,value in zip(box.center(),origin[:2])]
            height = box.max.Z-low[2]
            mate = target+" · 顶面贴合"
            if role=="knob":
                match = shaft_mate(context["parts"][target],local)
                if match:
                    gap,negative_depth,shift,height = match
                    radial = gap
                    mate = f"{target} · 同轴套入 {-negative_depth:.3f} mm · 径向 {gap:.3f} mm"
                    if gap<context["shaft_budget"]:
                        warning = "轴孔径向间隙不足，请核对实际配合"
                else:
                    warning = "轴径、插入深度与防转结构待确认"
        elif role=="display" and context.get("bracket"):
            support = context["bracket"]
            shift = [coord-value for coord,value in zip(support.center(),local["center"][:2])]
            height = support.max.Z-low[2]
            mate,warning = "支架顶面贴合","屏幕定位与排线待核对"
        else:
            warning = "未找到可靠的顶面配合位号"
    elif role=="bracket":
        if count<2:
            warning = "支架未找到双孔约束"
    else:
        warning = "待识别件保留原始坐标"
        shift,height,mate = [0,0],0,"原坐标"
        local["angles"] = [0,0,0]
    delta = spec.get("offset",[0,0,0])
    if any(delta):
        warning = " · ".join(filter(None,[warning,"已施加人工偏移，请核对实际配合"]))
    translation = rounded(value+change for value,change in zip([*shift,height],delta))
    if item["format"]=="stl":
        warning = " · ".join(filter(None,[warning,"STL 仅用包络，原始面未做实体配合验证"]))
    return dict(angles=local["angles"],translation=translation,role=role,target=target,
                radial=None if radial is None else round(radial-math.hypot(*delta[:2]),5),
                mate=mate,warning=warning,reason=spec.get("reason",""))


def assemble(batch, shapes, specs, data, cache, params, turns, reverse, check):
    board = data["board"]
    parts,evidence,notes = cache["parts"]
    holes = [item["xy"] for item in board["holes"]]
    context = dict(board=board,center=outline(board),holes=holes,used={},bounds=cache["bounds"],parts=parts,
                   hole_ids=[f"H{index+1}" for index in range(len(holes))],stand=params["stand"],
                   surface=cache["bounds"]["PCB_"+data["name"]].max.Z,base=False,
                   budget=params["placementTol"]+params["pcbTol"]+params["clearance"],
                   shaft_budget=params["placementTol"]+params["shellTol"]+params["clearance"],
                   rim=max(box.max.Z for box in cache["bounds"].values())+params["top"])
    context["reserved"] = {kind:{spec.get("target") for spec in specs.values() if spec["role"] in roles}
                           for kind,roles in (("spacer",["spacer"]),("screw",["screw"]),("controls",["button","knob","display"]))}
    order = list(ORDER)
    if reverse:
        order[3:5] = ["bracket","screw"]
        order[6:8] = ["lid","button"]
    poses,mechanical,plan = {},{},[]
    for role in order:
        if role=="board":
            plan.append(dict(id="board",title="安放主板",directions=["+Z",*SIDES]))
        for item in batch:
            label = item["id"]
            spec = specs[label]
            if spec["role"]!=role:
                continue
            check()
            pose = spec.get("pinned") or position(item,spec,context,turns.get(label,0))
            if spec.get("pinned") and role in ("spacer","screw") and pose["target"] in context["hole_ids"]:
                index = context["hole_ids"].index(pose["target"])
                used = context["used"].setdefault(role,set())
                if index in used:
                    raise ValueError(label+" · 锁定孔已占用")
                used.add(index)
            entity = transform(shapes[label],pose)
            if role=="button" and not pose["warning"] and not spec.get("pinned"):
                try:
                    gap = entity.distance_to(parts[pose["target"]])
                    pose["mate"] += f" · 距离 {gap:.3f} mm"
                    if gap>.05:
                        pose["warning"] = "按键与开关实体未接触"
                except Exception:
                    pose["warning"] = "按键接触面距离未确认"
            if role=="base":
                context.update(base=True,rim=entity.bounding_box().max.Z)
            if role=="bracket":
                context["bracket"] = entity.bounding_box()
            mechanical[label],poses[label] = entity,pose
            directions = ["+Z"] if role in ("spacer","screw","knob") else ["+Z",*SIDES,"-Z"]
            plan.append(dict(id=label,title="放置 "+label+" "+ROLES[role],directions=directions))
    groups = dict(board=parts,mechanical=mechanical)
    keys = {item["id"]:(item["sha"],item["format"],*poses[item["id"]]["angles"],*poses[item["id"]]["translation"])
            for item in batch}
    report = verify(groups,{},[],params["driver"],check,cache,evidence,trial=plan,pose_keys=keys)
    rows = []
    for label,pose in poses.items():
        if pose["radial"] is not None:
            loss = params["placementTol"]+params["shellTol"]+(params["pcbTol"] if pose["role"]=="screw" else 0)
            worst = pose["radial"]-loss
            risk = worst<params["clearance"]-1e-6
            rows.append(dict(name="径向 "+pose["target"],ref=label,nominal=pose["radial"],loss=loss,
                             worst=worst,deficit=max(0,params["clearance"]-worst),risk=risk))
            if risk and not pose["warning"]:
                pose["warning"] = "径向最坏间隙不足，请核对公差"
        if pose["warning"]:
            report["issues"].append(dict(state="review",phase="配合依据",moving=label,fixed="基准",detail=pose["warning"]))
            report["unchecked"] += 1
            report["motions"] = []
    report["fit"] = dict(rows=rows,target=params["clearance"],risks=sum(row["risk"] for row in rows),
                         required={},vents=[],trial=True)
    return groups,report,poses


def checkpoint(space, previous):
    file = space.root/"trial-progress.json"
    saved = read(file) if file.is_file() else {}
    if saved.get("input")==signature([space.batch,previous["params"],previous["replacements"]]):
        return saved
    return None


def solve(space, batch, params, cache, request):
    board = space.data["board"]
    ids = {item["id"] for item in batch}
    manual = request.get("manual",{})
    if not batch or not isinstance(manual,dict) or manual.keys()-ids:
        raise ValueError("请先导入本批零件")
    for spec in manual.values():
        validate(spec,board,True)
    if "order" in space.state["locks"]:
        raise ValueError("试装使用独立的机械件工序，请先解除装配顺序锁")
    remote = request.get("remote") is True
    start = monotonic()
    check = space.app.cancel_check
    def progress(text):
        space.emit("aiProgress",text=text)
    shapes = load_batch(space.root,batch,check,progress)
    previous = space.load(space.candidate or space.state["current"])
    last = previous.get("trial",{})
    pinned = {}
    for item in batch:
        label = item["id"]
        if manual.get(label,{}).get("locked"):
            if not any(old["instance"]==item["instance"] and old["sha"]==item["sha"] for old in last.get("batch",[])):
                raise ValueError(label+" · 请先试装新模型，再锁定位姿")
            pinned[label] = last["poses"][label]
    if request.get("resume") is True:
        saved = checkpoint(space,previous)
        if not saved:
            raise ValueError("试装输入已改变，无法恢复")
        progress("恢复上次已完成的配合计算并在本地复验")
        groups,report,poses = assemble(batch,shapes,saved["specs"],space.data,cache,params,saved["turns"],saved["reverse"],check)
        return groups,report,dict(batch=batch,poses=poses,**saved["result"])
    attempts,turns,feedback = [],{},None
    best = None
    model = space.app.service.public()["model"] if remote else "本地"
    specs = {item["id"]:dict(item.get("spec") or dict(role=item["role"],reason=item["reason"])) for item in batch}
    if not remote:
        for item in batch:
            label = item["id"]
            old = next((entry for entry in last.get("batch",[]) if entry["instance"]==item["instance"]),None)
            if (old and old["sha"]==item["sha"] and old["name"]==item["name"]
                    and old.get("spec")==item.get("spec") and label in last.get("recognized",{})):
                specs[label] = dict(last["recognized"][label])
    summary,mode = "使用已有识别结果进行本地配合","本地"
    rounds = 1 if request.get("single") is True else 3
    recognized = specs
    for index in range(rounds):
        space.guard()
        if index and monotonic()-start>180:
            break
        if remote and index<2:
            progress("AI 识别配合特征" if not index else "AI 根据干涉反馈优化配合")
            try:
                suggestions,summary,mode = recognize(space.app.service,batch,board,request,feedback,check)
                for label,spec in suggestions.items():
                    if any(spec.get(key)!=specs[label].get(key) for key in ("role","target","yaw")):
                        turns[label] = 0
                recognized = suggestions
            except ValueError as error:
                check()
                if not best:
                    raise
                attempts.append(dict(note="AI 复核中断，保留已有试装 · "+str(error)[:100]))
                break
        specs = recognized.copy()
        for label,spec in manual.items():
            if label in pinned:
                pose = pinned[label]
                specs[label] = dict(role=pose["role"],target=pose["target"],pinned=pose)
                continue
            if "role" in spec and spec["role"]!=specs[label]["role"]:
                specs[label] = dict(role=spec["role"],reason="手动指定角色")
            specs[label] = dict(specs[label],**spec,fixedYaw="yaw" in spec)
        progress(f"试装 {index+1}/{rounds} · 核对实体与装入路径")
        try:
            if sum(spec["role"]=="base" for spec in specs.values())>1:
                raise ValueError("仅支持一个底壳，请手动修正识别角色")
            groups,report,poses = assemble(batch,shapes,specs,space.data,cache,params,turns,index==1,check)
        except ValueError as error:
            check()
            if not best:
                raise
            attempts.append(dict(note="本轮配合无效，保留已验证候选 · "+str(error)[:100]))
            break
        score = (report["blocked"]+report["unchecked"],report["blocked"],report["fit"]["risks"])
        attempts.append(dict(number=index+1,blocked=report["blocked"],unchecked=report["unchecked"],
                             summary=summary,order=report["steps"],mode=mode))
        if best is None or score<best[0]:
            best = score,groups,report,poses,index+1,summary,recognized
            save(space.root/"trial-progress.json",dict(input=signature([batch,params,previous["replacements"]]),
                 specs=specs,turns=turns,reverse=index==1,
                 result=dict(attempts=attempts,chosen=index+1,summary=summary,model=model,manual=manual,recognized=recognized)))
        feedback = dict(poses=poses,issues=report["issues"][:16])
        affected = {issue[key] for issue in report["issues"] for key in ("moving","fixed")} & ids
        if not affected:
            break
        for label in affected:
            turns[label] = turns.get(label,0)+1
    _,groups,report,poses,chosen,summary,recognized = best
    return groups,report,dict(batch=batch,poses=poses,attempts=attempts,chosen=chosen,manual=manual,recognized=recognized,
                               summary=summary,model=model)
