from copy import deepcopy

from board_model import number, outline, pcba
from pilot_fit import TOLERANCES, corner_supports, separation, shell_fit, vent_layout


DEFAULT = dict(wall=2, side=2, top=3, stand=6, radius=3, screw=2.5, driver=6.4, vents=0,
               mount=False, nuts=False, washers=True, cornerPads=False, shaftGap=.3, openings={}, sizes={}, sources={}, confirmed=[],
               through=False, brackets=[], order=["supports", "board", "fasteners", "brackets", "lid", "knobs"], **TOLERANCES)
LIMITS = dict(wall=(.6, 15), side=(.2, 100), top=(-30, 100), stand=(1, 100), radius=(0, 100),
              screw=(1, 10), driver=(1, 40), vents=(0, 32), shaftGap=(.05,1), **{key:(0,5) for key in TOLERANCES})
TITLES = dict(supports="放置隔柱", board="安放主板", fasteners="安装紧固件",
              brackets="放置支架", lid="从内侧预装按键帽和导光柱后合盖", knobs="装入旋钮")


def merge(data, initial, patch, locks=(), manual=False):
    if not isinstance(patch, dict) or set(patch)-DEFAULT.keys():
        raise ValueError("存在未知设计参数，请检查参数列表")
    result = deepcopy(initial)
    refs = data["board"]["components"]
    for key, value in patch.items():
        if key in locks and value != initial[key]:
            raise ValueError("已锁定参数 · "+key)
        if key in LIMITS:
            number(value, *LIMITS[key])
            if key == "vents" and type(value) is not int:
                raise ValueError("散热孔数量必须是整数")
        elif key in ("mount", "nuts", "washers", "cornerPads", "through"):
            if type(value) is not bool:
                raise ValueError("安装选项应为布尔值")
        elif key == "order":
            if not isinstance(value, list) or sorted(value) != sorted(TITLES):
                raise ValueError("装配顺序必须包含全部零件组且不可重复")
        elif key == "brackets":
            if not isinstance(value, list) or len(value) > 16:
                raise ValueError("支架数量超出限制")
            for spec in value:
                if len(spec) != 7:
                    raise ValueError("支架需要中心 XY、底高、长宽高和通孔直径")
                for index, param in enumerate(spec):
                    number(param, -10000 if index < 3 else 0 if index == 6 else .1, 10000 if index < 3 else 500)
                if spec[-1] >= min(spec[3:5]):
                    raise ValueError("支架通孔超出实体")
        elif key == "confirmed":
            if not manual or not isinstance(value, list) or set(value)-refs.keys():
                raise ValueError("仅用户可确认尺寸")
        else:
            if not isinstance(value, dict) or set(value)-refs.keys():
                raise ValueError("参数中包含未知位号")
            for ref, entry in value.items():
                if entry is None:
                    result[key].pop(ref, None)
                else:
                    if key == "sizes":
                        if not isinstance(entry, list) or len(entry) != 3:
                            raise ValueError("需要长宽高三个尺寸")
                        for dim in entry:
                            number(dim)
                    if key == "sources" and (not isinstance(entry, str) or len(entry)>300):
                        raise ValueError("尺寸来源必须是文字")
                    if key == "openings":
                        validate_opening(entry)
                    result[key][ref] = entry
                if key in ("sizes", "sources") and ref in result["confirmed"] and entry != initial[key].get(ref):
                    result["confirmed"].remove(ref)
            continue
        result[key] = value
    return result


def validate_opening(spec):
    if not isinstance(spec, dict) or spec.get("face") not in ("top", "bottom", "left", "right", "front", "back", "internal"):
        raise ValueError("开孔方向无效")
    if spec.get("type", "rect") not in ("rect", "round", "key", "light", "knob"):
        raise ValueError("开孔类型无效")
    if spec.get("type") in ("key", "light", "knob") and spec["face"]!="top":
        raise ValueError("键帽、导光柱与旋钮仅支持顶面安装")
    for key in spec.keys()-{"face", "type"}:
        if key not in ("width", "height", "dx", "dy", "plugWidth", "plugHeight", "travel"):
            raise ValueError("未知开孔参数 · "+key)
        number(spec[key], -500 if key in ("dx", "dy") else .01, 500)


def rect(width, depth, height, radius=0):
    from build123d import Box, Axis, fillet
    box = Box(width, depth, height)
    radius = min(radius, min(width, depth)/2-.01)
    return fillet(box.edges().filter_by(Axis.Z), radius) if radius > .01 else box


def dense_leds(board):
    return sum(ref.startswith("LED") for ref in board["components"]) > 16


def default_openings(data):
    openings = {}
    array = dense_leds(data["board"])
    for ref, item in data["board"]["components"].items():
        if item["layer"] != 1 or (array and ref.startswith("LED")):
            continue
        kind = next((kind for prefix, kind in (("SW", "key"), ("ENC", "knob"), ("LED", "light"),
                    ("LCD", "rect"), ("TFT", "rect")) if ref.startswith(prefix)), None)
        if kind:
            openings[ref] = dict(face="top", type=kind)
    return openings


def housing(data, params, groups, notes, tools, bounds, fit):
    from build123d import Box, Cylinder, Pos, RegularPolygon, extrude
    board = data["board"]
    center_x, center_y = outline(board)
    wall, side, height = params["wall"], params["side"], params["stand"]
    surface = bounds["PCB_"+data["name"]].max.Z
    inside_x, inside_y = (dim+side*2 for dim in board["size"])
    width, depth = inside_x+2*wall, inside_y+2*wall
    ceiling = fit["ceiling"]
    if ceiling <= surface:
        raise ValueError("上盖低于板面，需增加顶隙")
    radius = params["radius"]
    if radius >= min(inside_x, inside_y)/2:
        raise ValueError("圆角半径过大")
    bottom = Pos(center_x, center_y, (ceiling-wall)/2)*rect(width, depth, ceiling+wall, radius)
    bottom -= Pos(center_x, center_y, (ceiling+1)/2)*rect(inside_x, inside_y, ceiling+1, max(0, radius-wall))
    lid = Pos(center_x, center_y, ceiling+wall/2)*rect(width, depth, wall, radius)
    def cylinder(horizontal, vertical, low, high, diameter):
        return Pos(horizontal, vertical, (low+high)/2)*Cylinder(diameter/2, high-low)
    def ring(horizontal, vertical, low, high, diameter, inner):
        return cylinder(horizontal, vertical, low, high, diameter)-cylinder(horizontal, vertical, low-1, high+1, inner)
    def opening_cut(part, cutter, ref):
        result = part-cutter
        if not result.is_valid or len(result.solids())!=1 or result.volume>=part.volume-1e-6:
            raise ValueError(f"{ref} · 开孔未切除材料或导致壳体分离")
        remaining = result & cutter
        if remaining and sum(solid.volume for solid in remaining.solids())>1e-6:
            raise ValueError(f"{ref} · 开孔未切穿")
        return result
    screw = params["screw"]
    for index, hole in enumerate(board["holes"], 1):
        horizontal, vertical = hole["xy"]
        if hole["diameter"] < screw+.1:
            notes.append(f"H{index} · 孔径 {hole['diameter']:.2f} mm 与 M{screw} 配合待复核")
        inner = screw+(.9 if params["through"] else .15)
        bottom -= cylinder(horizontal, vertical, -wall-1, 1, inner)
        groups["supports"][f"Spacer{index}"] = ring(horizontal, vertical, 0, height, screw+3, inner)
        base = surface
        if params["through"]:
            if not params["nuts"] or ceiling <= surface+.5:
                raise ValueError("贯穿锁盖需要底部螺母与上部压柱空间")
            lid = opening_cut(lid,cylinder(horizontal,vertical,ceiling-1,ceiling+wall+1,inner),f"H{index}")
            groups["brackets"][f"Clamp{index}"] = ring(horizontal,vertical,surface,ceiling,screw+3,inner)
            base = ceiling+wall
        if params["washers"]:
            groups["fasteners"][f"Washer{index}"] = ring(horizontal, vertical, base, base+.5, screw+2.4, inner)
            base += .5
        tip = -wall
        if params["nuts"]:
            tip -= screw
            nut = Pos(horizontal, vertical, tip)*extrude(RegularPolygon(screw, 6), amount=screw)
            groups.setdefault("nuts", {})[f"Nut{index}"] = nut-cylinder(horizontal, vertical, tip-1, 0, screw+.05)
        bolt = cylinder(horizontal, vertical, tip, base, screw)+cylinder(horizontal, vertical, base, base+screw*.65, screw*1.8)
        if params["through"]:
            for length,breadth in ((1.18,.24),(.24,1.18)):
                bolt -= Pos(horizontal,vertical,base+screw*.65)*Box(length*screw,breadth*screw,screw*.4)
        groups["fasteners"][f"Screw{index}"] = bolt
        tools[f"Driver{index}"] = ("fasteners", cylinder(horizontal, vertical, base+screw*.65, ceiling+wall+60, params["driver"]))
    if board["holes"] and not params["nuts"]:
        notes.append("固定柱与底壳连接方式及有效牙深待确认，螺纹以名义直径表示")
    if not board["holes"] and params["cornerPads"]:
        areas = corner_supports(board,bounds,params)
        for index, (horizontal,vertical,length,breadth) in enumerate(areas,1):
            groups["supports"][f"Pad{index}"] = Pos(horizontal,vertical,height/2)*Box(length,breadth,height)
        notes.append("四角垫块仅提供下方支撑，需确认粘接、侧向定位和压紧方式" if areas else
                     "四角空间不足，未布置垫块，请另行设计固定结构")
    elif not board["holes"]:
        notes.append("未找到安装孔，请补充固定结构")
    if dense_leds(board) and not any(ref.startswith("LED") and spec["face"]=="top" for ref,spec in params["openings"].items()):
        notes.append("超过 16 个 LED，未自动逐灯开孔，请指定显示窗口或透光盖方案")
    for index, spec in enumerate(params["brackets"], 1):
        horizontal, vertical, low, length, breadth, high, bore = spec
        support = Pos(horizontal, vertical, low+high/2)*Box(length, breadth, high)
        if bore:
            support -= cylinder(horizontal, vertical, low-1, low+high+1, bore)
        groups["brackets"][f"Bracket{index}"] = support
    keepouts = {}
    web = max(1, 2*params["shellTol"]+params["clearance"])
    for ref, spec in params["openings"].items():
        face = spec["face"]
        if face == "internal":
            continue
        box = bounds[ref]
        horizontal, vertical, level = box.center()
        kind = spec.get("type", "rect")
        top = face in ("top", "bottom")
        along_x = face in ("left", "right")
        length = spec.get("width", (box.size.Y if along_x else box.size.X)+1)
        breadth = spec.get("height", (box.size.Y if top else box.size.Z)+1)
        if top:
            horizontal += spec.get("dx", 0)
            vertical += spec.get("dy", 0)
            level = ceiling+wall/2 if face == "top" else -wall/2
            if (abs(horizontal-center_x)+length/2 >= inside_x/2 or
                    abs(vertical-center_y)+(breadth if kind == "rect" else length)/2 >= inside_y/2):
                raise ValueError(f"{ref} · 开孔越过内腔边缘")
            cut = Pos(horizontal, vertical, level)*(Box(length, breadth, wall+2) if kind == "rect" else Cylinder(length/2, wall+2))
            if face == "top":
                extra = {"key":1.8,"knob":5}.get(kind,0)
                region = [horizontal, vertical, length+extra, breadth if kind=="rect" else length+extra]
                for other, area in keepouts.items():
                    if separation(area, region) < web:
                        notes.append(f"{ref} / {other} · 顶面开孔或控件的包络间隙不足 {web:g} mm")
                keepouts[ref] = region
                lid = opening_cut(lid,cut,ref)
            else:
                bottom = opening_cut(bottom,cut,ref)
            if kind in ("rect","round") and ref.startswith(("J","CN","USB")):
                sign = 1 if face=="top" else -1
                start = box.max.Z if sign>0 else box.min.Z
                end = level+sign*(wall+20)
                plug_width = number(spec.get("plugWidth",length-.4))
                plug_height = number(spec.get("plugHeight",breadth-.4))
                plug = Box(plug_width,plug_height,abs(end-start)) if kind=="rect" else Cylinder(plug_width/2,abs(end-start))
                tools["Plug_"+ref] = ("end",Pos(horizontal,vertical,(start+end)/2)*plug)
                if "plugWidth" not in spec or (kind=="rect" and "plugHeight" not in spec):
                    notes.append(f"{ref} · 配套插头包络待确认")
            if kind in ("key", "knob", "light") and face == "top":
                low = box.max.Z+.1
                shaft_diameter = length-2*params["shaftGap"]
                if low >= ceiling-.7 or shaft_diameter < .6-1e-6:
                    notes.append(f"{ref} · 控件上方不足 0.8 mm 或杆径不足 0.6 mm，无法安装")
                    fit.setdefault("missing",[]).append(ref)
                    continue
                shaft = cylinder(horizontal, vertical, low, ceiling+wall+1, shaft_diameter)
                if kind == "key":
                    if shaft_diameter>=5 and ceiling-low>2:
                        shaft = ring(horizontal,vertical,ceiling-1,ceiling+wall+.5,shaft_diameter,shaft_diameter-1.6)
                        shaft += cylinder(horizontal,vertical,ceiling+wall+.5,ceiling+wall+1.6,shaft_diameter)
                        shaft += cylinder(horizontal,vertical,low,ceiling+wall+.6,min(3,shaft_diameter-2))
                    shaft += ring(horizontal, vertical, ceiling-.65, ceiling-.15, length+1.8, shaft_diameter-.4)
                    if "travel" not in spec:
                        notes.append(f"{ref} · 按压行程待确认")
                    if spec.get("travel", .1) > ceiling-.65-low:
                        notes.append(f"{ref} · 按键挡边下方行程不足")
                if kind == "knob":
                    shaft += cylinder(horizontal, vertical, ceiling+wall+.4, ceiling+wall+6, length+5)
                groups["knobs" if kind == "knob" else "lid"][kind+"_"+ref] = shaft
        else:
            if kind != "rect":
                raise ValueError("侧面接口使用矩形开孔")
            level += spec.get("dy", 0)
            sign = 1 if face in ("right", "back") else -1
            if along_x:
                horizontal = center_x+sign*(inside_x+wall)/2
                vertical += spec.get("dx", 0)
            else:
                vertical = center_y+sign*(inside_y+wall)/2
                horizontal += spec.get("dx", 0)
            if (abs(vertical-center_y) + length/2 >= inside_y/2 if along_x else
                    abs(horizontal-center_x) + length/2 >= inside_x/2) or level+breadth/2 <= 0 or level-breadth/2 >= ceiling:
                raise ValueError(f"{ref} · 开孔位置超出侧壁")
            cut = Pos(horizontal, vertical, level)*Box(wall+2 if along_x else length, length if along_x else wall+2, breadth)
            bottom = opening_cut(bottom,cut,ref)
            if level-breadth/2 < 0 or level+breadth/2 > ceiling:
                notes.append(f"{ref} · 开孔跨越壳体分界面")
            gap = spec.get("plugWidth", length-.4)
            high = spec.get("plugHeight", breadth-.4)
            edge = (box.max if sign > 0 else box.min)
            start = edge.X if along_x else edge.Y
            end = (horizontal if along_x else vertical)+sign*(wall+20)
            middle = (start+end)/2
            span = abs(end-start)
            tools["Plug_"+ref] = ("end", Pos(middle if along_x else horizontal, vertical if along_x else middle, level)*
                                  Box(span if along_x else number(gap), number(gap) if along_x else span, number(high)))
            if "plugWidth" not in spec or "plugHeight" not in spec:
                notes.append(f"{ref} · 配套插头包络待确认")
    for ref in data["board"]["components"]:
        if ref.startswith(("J", "CN", "USB")) and ref not in params["openings"]:
            notes.append(f"{ref} · 需指定内部连接或开孔方向")
    if params["mount"]:
        for sign in (-1, 1):
            bottom -= cylinder(center_x+sign*inside_x*.25, center_y, -wall-1, 1, 4)
    inset = max(0, radius-wall)*(1-2**-.5)
    fit["cavity"] = [center_x-inside_x/2+inset,center_y-inside_y/2+inset,
                     center_x+inside_x/2-inset,center_y+inside_y/2-inset]
    fit["vents"] = vent_layout((center_x,center_y), (inside_x-2*inset,inside_y-2*inset),
                               params["vents"], list(keepouts.values()), web)
    for index, (horizontal, vertical, length, breadth) in enumerate(fit["vents"]):
        cut = Pos(horizontal, vertical, ceiling+wall/2)*Box(length, breadth, wall+2)
        lid = opening_cut(lid,cut,f"散热孔 {index+1}")
    if len(fit["vents"]) < params["vents"]:
        notes.append(f"顶面空间不足，散热孔实际布置 {len(fit['vents'])}/{params['vents']}，请调整窗口或孔数")
    groups["base"]["Base"] = bottom
    groups["lid"]["Cover"] = lid
    notes.append("贯穿螺钉、压柱与螺母按名义尺寸示意，牙长、夹紧力及防松待实测" if params["through"] else "上盖锁合方式和实物公差待确认")


def geometry(data, params, full, replacements, check=lambda: None, board_cache=None, fit=None):
    if board_cache is None:
        bounds = {}
        board, evidence, notes = pcba(data, params, params["stand"], replacements, check, bounds=bounds)
    else:
        board, evidence, notes = board_cache["parts"]
        bounds = board_cache["bounds"]
        notes = list(notes)
    groups = {key:{} for key in ["base", *TITLES]}
    groups["board"] = board
    tools = {}
    if full:
        if fit is None:
            fit = {}
        fit.update(shell_fit(data,params,bounds))
        housing(data, params, groups, notes, tools, bounds, fit)
    return {key:items for key, items in groups.items() if items}, evidence, notes, tools
