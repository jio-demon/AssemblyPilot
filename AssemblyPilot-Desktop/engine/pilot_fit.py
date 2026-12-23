import math

from board_model import outline


TOLERANCES = dict(shellTol=.15, pcbTol=.1, placementTol=.1, clearance=.2)
SIDES = {"left":"左壁", "right":"右壁", "front":"前壁", "back":"后壁"}


def separation(first, second):
    return max(abs(first[axis]-second[axis])-(first[axis+2]+second[axis+2])/2 for axis in (0, 1))


def vent_layout(center, inside, count, keepouts, gap):
    if not count:
        return []
    width, depth = inside
    length = depth*.35
    slots = []
    step = max(3.5, 1.5+gap)
    columns = min(256, int(width/step)+1)
    offsets = sorted(range(-columns, columns+1), key=lambda index: abs(index+(count-1)%2/2))
    for row in (0, -.25, .25):
        for index in offsets:
            offset = (index+(count-1)%2/2)*step
            if abs(offset)+.75+gap > width/2 or abs(row)*depth+length/2+gap > depth/2:
                continue
            slot = [center[0]+offset, center[1]+depth*row, 1.5, length]
            if all(separation(slot, other) >= gap-1e-7 for other in keepouts+slots):
                slots.append(slot)
                if len(slots) == count:
                    return slots
    return slots


def edge_gaps(board, box):
    center_x, center_y = outline(board)
    width, depth = board["size"]
    return dict(left=box.min.X-center_x+width/2, right=center_x+width/2-box.max.X,
                front=box.min.Y-center_y+depth/2, back=center_y+depth/2-box.max.Y)


def corner_supports(board, bounds, params):
    center = outline(board)
    margin = sum(params[key] for key in TOLERANCES)
    inset = board.get("cornerRadius",0)*(1-2**-.5)+margin+1.5
    if min(board["size"]) < 2*inset+6:
        return []
    obstacles = []
    for ref, box in bounds.items():
        if ref in board["components"] and box.min.Z < params["stand"]+margin:
            obstacles.append([box.center().X,box.center().Y,box.size.X,box.size.Y])
    for step in (0, 2, 4, 6):
        offsets = [dim/2-inset-step for dim in board["size"]]
        if min(offsets)<3:
            break
        areas = [[center[0]+horizontal*offsets[0],center[1]+vertical*offsets[1],3,3]
                 for horizontal in (-1,1) for vertical in (-1,1)]
        if all(separation(area,other) >= margin for area in areas for other in obstacles):
            return areas
    return []


def shell_fit(data, params, bounds):
    board = data["board"]
    plate = "PCB_"+data["name"]
    surface = bounds[plate].max.Z
    ceiling = max([surface+params["screw"]+2]+[box.max.Z for box in bounds.values()])+params["top"]
    budget = params["shellTol"]+params["pcbTol"]+params["placementTol"]
    target = params["clearance"]
    rows = []

    def add(name, ref, nominal, loss):
        worst = nominal-loss
        rows.append(dict(name=name, ref=ref, nominal=nominal, loss=loss, worst=worst,
                         deficit=max(0, target-worst), risk=worst < target-1e-6))

    sides = {ref:edge_gaps(board, box) for ref, box in bounds.items()}
    for face, name in SIDES.items():
        ref = min(sides, key=lambda key: sides[key][face])
        add(name, ref, sides[ref][face]+params["side"], budget)
    highest = max(bounds, key=lambda ref: bounds[ref].max.Z)
    lowest = min(bounds, key=lambda ref: bounds[ref].min.Z)
    add("上盖", highest, ceiling-bounds[highest].max.Z, budget)
    add("底板", lowest, bounds[lowest].min.Z, budget)
    for index, hole in enumerate(board["holes"], 1):
        add("螺钉径向", f"H{index}", (hole["diameter"]-params["screw"])/2, params["pcbTol"]+params["placementTol"])
    for ref, spec in params["openings"].items():
        if spec["face"] == "internal":
            continue
        kind = spec.get("type", "rect")
        if kind in ("key","knob","light"):
            add("控件径向", ref, params["shaftGap"], 2*params["shellTol"]+params["placementTol"])
        elif ref.startswith(("J","USB","CN")) or spec["face"] in SIDES:
            box = bounds[ref]
            across = box.size.Y if spec["face"] in ("left","right") else box.size.X
            width = spec.get("width", across+1)
            height = spec.get("height", (box.size.Z if spec["face"] in SIDES else box.size.Y)+1)
            gap = (width-spec.get("plugWidth", width-.4))/2
            if kind == "rect":
                gap = min(gap, (height-spec.get("plugHeight", height-.4))/2)
            add("插头与孔壁", ref, gap, budget)
    required = {}
    for key, items in (("side",rows[:4]), ("top",rows[4:5]), ("stand",rows[5:6])):
        extra = max(item["deficit"] for item in items)
        if key == "side":
            inner = max(0,params["radius"]-params["wall"])
            extra = max(extra, inner*(1-1/math.sqrt(2))+target+budget-min(item["nominal"] for item in items))
        if extra > 1e-6:
            required[key] = math.ceil((params[key]+extra)*100-1e-7)/100
    return dict(rows=rows, target=target, risks=sum(row["risk"] for row in rows),
                required=required, ceiling=ceiling, vents=[])


def suggest(data, params, bounds, locks):
    board = data["board"]
    fit = shell_fit(data, params, bounds)
    patch, notes = {}, []
    for key, value in fit["required"].items():
        if key in locks or value > 100:
            notes.append(f"{key} 已锁定或超出范围，建议至少 {value:g} mm")
        else:
            patch[key] = value
    if not board["holes"] and not params["brackets"] and "cornerPads" not in locks:
        patch["cornerPads"] = True
    radial = params["clearance"]+2*params["shellTol"]+params["placementTol"]
    if radial > params["shaftGap"] and any(row["name"]=="控件径向" for row in fit["rows"]):
        if "shaftGap" in locks or radial > 1:
            notes.append("控件径向间隙受限，请核对公差与导向结构")
        else:
            patch["shaftGap"] = round(radial,6)
            notes.append("按公差预算减小控件杆径，保留孔径，请核对导向、晃动与强度")
    if "openings" in locks:
        notes.append("开孔已锁定，保留现有接口与窗口")
        return patch, notes
    openings = {}
    margin = sum(params[key] for key in TOLERANCES)
    for ref, item in board["components"].items():
        if ref in params["openings"] or "USB" not in item["footprint"].upper() or not ref.startswith(("J","USB","CN")):
            continue
        box = bounds[ref]
        edges = sorted(edge_gaps(board, box).items(), key=lambda item:item[1])
        face, distance = edges[0]
        if distance > 2 or edges[1][1]-distance < 1:
            notes.append(f"{ref} · 接口朝向不确定，请指定开孔方向")
            continue
        span = box.size.Y if face in ("left","right") else box.size.X
        openings[ref] = dict(face=face,type="rect",width=span+2*margin,height=box.size.Z+2*margin,
                             plugWidth=span,plugHeight=box.size.Z)
        notes.append(f"{ref} · 按最近的{SIDES[face]}开孔，插头暂用插座包络，请核对朝向、插入深度和线缆")
    leds = [ref for ref, item in board["components"].items() if ref.startswith("LED") and item["layer"] == 1]
    if len(leds)>16 and not set(leds).intersection(params["openings"]):
        anchor = leds[0]
        low = [min(tuple(bounds[ref].min)[axis] for ref in leds)-margin for axis in (0,1)]
        high = [max(tuple(bounds[ref].max)[axis] for ref in leds)+margin for axis in (0,1)]
        window = [(high[0]+low[0])/2,(high[1]+low[1])/2,high[0]-low[0],high[1]-low[1]]
        center = outline(board)
        origin = bounds[anchor].center()
        conflicts = [ref for ref, box in bounds.items() if ref in board["components"] and ref not in leds
                     and board["components"][ref]["layer"] == 1
                     and separation(window, [box.center().X, box.center().Y, box.size.X, box.size.Y]) < margin]
        inside = all(abs(window[axis]-center[axis])+window[axis+2]/2+margin <
                     board["size"][axis]/2+patch.get("side", params["side"]) for axis in (0,1))
        if inside and not conflicts and max(window[2:])<=500:
            openings[anchor] = dict(face="top",type="rect",width=window[2],height=window[3],
                                    dx=window[0]-origin.X,dy=window[1]-origin.Y)
            notes.append(f"{anchor} · {len(leds)} 颗 LED 共用顶窗，需另配透光件")
        else:
            notes.append("LED 窗口靠近边缘或其他器件，保留顶盖，请检查 "+ "、".join(conflicts[:5]))
    if openings:
        patch["openings"] = openings
    return patch, notes
