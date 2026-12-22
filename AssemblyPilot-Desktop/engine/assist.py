import csv
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from analysis import positive, read


DEFAULTS = dict(side=2, top=2, support=6, wall=2, gap=1, thread=2.5, length=10,
                minimum=2, depth=3, outer=6, bore=2.9, kind="sleeve", source="", screwCode="", supportCode="")


def settings(values):
    options = {**DEFAULTS, **values}
    if options["kind"] not in ("sleeve", "post") or options["thread"] not in (2, 2.5, 3, 4):
        raise ValueError("请选择支持的紧固件规格")
    for key, default in DEFAULTS.items():
        if isinstance(default, str):
            options[key] = str(options[key]).strip()[:200]
        else:
            options[key] = positive(options[key])
    return {key:options[key] for key in DEFAULTS}


def suggestions(inputs, data):
    refs = set(data["board"]["components"])-set(inputs.manual)
    refs = [ref for ref in refs if not data["models"].get(ref, {}).get("height_mm")]
    candidates = {ref:[] for ref in refs}
    if not refs:
        return {}
    if inputs.hashes.get("pcba","missing") != "missing":
        try:
            from intake import load_step, sections
            parts = sections(load_step(inputs.files["pcba"], inputs.hashes["pcba"]))
            bodies = [part for label,part in parts.items() if label.startswith("PCB_")]
            if len(bodies) == 1:
                base = bodies[0].bounding_box()
                for ref in refs:
                    if ref not in parts:
                        continue
                    bounds = parts[ref].bounding_box()
                    height = round(bounds.max.Z-base.max.Z, 4)
                    xy = data["board"]["components"][ref]["xy"]
                    if height > 0 and bounds.min.Z >= base.max.Z-.01 and all(
                            low-.01 <= coord <= high+.01 for low,coord,high in zip(bounds.min,xy,bounds.max)):
                        candidates[ref].append(dict(height=height, source=inputs.files["pcba"].name+" · STEP 包围盒"))
        except (OSError, ValueError, RuntimeError):
            pass
    for name, file in inputs.cases.items():
        if name == inputs.case:
            continue
        spec = read(file)
        if inputs.case and spec.get("revision") != inputs.revision:
            continue
        for ref in refs:
            model = spec.get("models", {}).get(ref, {})
            height = model.get("height_mm")
            if isinstance(height, (int,float)) and math.isfinite(height) and height > 0 and not any(
                    item["height"] == height for item in candidates[ref]):
                candidates[ref].append(dict(height=height, source=f'{spec.get("revision","")} / {name} · {model.get("source","工程记录")}'))
    return candidates


def design(data, result):
    board = data["board"]
    config = settings(data["options"].get("design", {}))
    models = result.get("models", {})
    measured = data["options"].get("heights", {})
    heights, unknown, pending = {}, [], []
    left, back = map(min, zip(*board["outline"]))
    right, front = map(max, zip(*board["outline"]))
    sides = [left, back, right, front]
    for ref, component in board["components"].items():
        model = data["models"].get(ref, {})
        height = measured.get(ref, {}).get("height", model.get("height_mm"))
        bounds = models.get(ref, {}).get("step_bounds")
        if bounds:
            for axis in (0, 1):
                sides[axis] = min(sides[axis], bounds[0][axis])
                sides[axis+2] = max(sides[axis+2], bounds[1][axis])
        if component["layer"] != 1 or not height or height <= 0:
            unknown.append(ref)
            continue
        if ref not in measured:
            pending.append(ref)
        heights[ref] = dict(height=height, source=measured.get(ref, {}).get("source") or model.get("source"),
                            confirmed=ref in measured, xy=component["xy"])
    peak = max(heights, key=lambda ref:heights[ref]["height"], default=None)
    stack = config["support"] + board["thickness"]
    height = stack + (heights[peak]["height"] if peak else 0) + config["top"]
    margin = config["side"]
    cavity = [round(value, 4) for value in (sides[0]-margin, sides[1]-margin, sides[2]+margin, sides[3]+margin)]
    inner = [round(value, 3) for value in (cavity[2]-cavity[0], cavity[3]-cavity[1], height)]
    outer = [round(value+2*config["wall"], 3) for value in inner]
    holes = []
    for index, hole in enumerate(board["holes"], 1):
        left_x, back_y = hole["xy"]
        name = next((name for name, xy in data["axes"].items() if math.dist(xy, hole["xy"]) < .005), f"孔{index}")
        edge = min(left_x-left, right-left_x, back_y-back, front-back_y)
        holes.append(dict(name=name, xy=[round(value, 4) for value in hole["xy"]],
                          diameter=round(hole["diameter"], 4), edge=round(edge-config["outer"]/2, 4)))
    warnings = []
    if unknown:
        warnings.append("未纳入高度估算（缺尺寸或非顶层） · "+"、".join(unknown))
    if pending:
        warnings.append(f"{len(pending)} 个高度沿用工程包络，需按实物或规格书确认")
    if not models:
        warnings.append("未取得已配准器件边界，平面仅按板框估算")
    if any(entry["edge"] < 0 for entry in holes):
        warnings.append("支撑件超出板边，请核对外径和壁面")
    access = round(data["tool"]+2*config["gap"], 3) if data["tool"] and data["axes"].get("H3") else None
    if access and (not data.get("bore") or data["bore"] < access):
        warnings.append(f"H3 尚未检出满足目标的同轴通孔，建议核对 Ø{access:g} mm 及夹头路径")
    if data["case"] and (config["support"] != 6 or config["kind"] != "sleeve" or
                         config["length"] != 10 or config["thread"] != 2.5 or config["outer"] != 6 or config["bore"] != 2.9):
        warnings.append("候选紧固方案与终端原模型不同，需更新 STEP 后再做装配复验")
    advice = []
    if result.get("edges", {}).get("S→P"):
        advice.append("主板会挡住支架滑入，保留侧向装板空间并先装支架")
    for axis, excess, direction in [(0, left-sides[0], "−X"), (1,back-sides[1],"−Y"),
                                    (0,sides[2]-right,"+X"), (1,sides[3]-front,"+Y")]:
        if excess > .01:
            edge = (right,front)[axis] if direction.startswith("+") else (left,back)[axis]
            refs = [ref for ref,entry in models.items() if entry.get("step_bounds") and
                    (entry["step_bounds"][1][axis] > edge+.01 if direction.startswith("+")
                     else entry["step_bounds"][0][axis] < edge-.01)]
            advice.append(f'{"、".join(refs)} 沿 {direction} 伸出板边 {excess:.2f} mm，核对侧壁开口与插拔空间')
    return dict(config=config, cavity=cavity, inner=inner, outer=outer, holes=holes, peak=peak,
                heights=heights, unknown=unknown, pending=pending, access=access, warnings=warnings, advice=advice,
                hardware=hardware(config, board, holes))


def hardware(config, board, holes):
    post = config["kind"] == "post"
    thread = config["thread"]
    grip = board["thickness"] + (0 if post else config["support"])
    depth = min(config["support"], config["depth"]) if post else config["depth"]
    engagement = round(config["length"]-grip, 4)
    clearance = min((round((hole["diameter"]-thread)/2, 4) for hole in holes), default=None)
    warnings = []
    if clearance is None or clearance <= 0:
        warnings.append("无安装孔或最小孔径不足，无法穿入")
    if not post and not thread < config["bore"] < config["outer"]:
        warnings.append("隔套内径应大于螺纹公称直径且小于外径")
    if config["outer"] <= thread or any(hole["edge"] < 0 or config["outer"] <= hole["diameter"] for hole in holes):
        warnings.append("支承面不足或越过板边")
    if any(math.dist(hole["xy"], prior["xy"]) < config["outer"]
           for index,hole in enumerate(holes) for prior in holes[:index]):
        warnings.append("相邻支撑件重叠")
    if engagement < config["minimum"]:
        warnings.append("旋入长度不足，需加长螺钉或调整叠厚")
    if engagement >= depth:
        warnings.append("旋入达到或超过可用深度，存在顶底风险")
    candidates = [length for length in (3,4,5,6,8,10,12,14,16,18,20,25,30)
                  if config["minimum"] <= round(length-grip, 4) < depth]
    items = [dict(name="主板螺钉", spec=f'M{thread:g} × {config["length"]:g}', qty=len(holes), code=config["screwCode"]),
             dict(name="内螺纹铜柱" if post else "绝缘隔套",
                  spec=(f'M{thread:g} · ' if post else f'内径 {config["bore"]:g} · ')+f'外径 {config["outer"]:g} × 高 {config["support"]:g}',
                  qty=len(holes), code=config["supportCode"])]
    return dict(grip=round(grip, 4), engagement=engagement, clearance=clearance, candidates=candidates,
                warnings=warnings, items=items, depth=depth)


CATALOG_COLUMNS = ["类型","订货号","螺纹","长度或高度","外径","内径","可用牙深","来源"]


def match_catalog(file, plan):
    matches = []
    if not file.is_file():
        return dict(items=[], message="尚未关联选型表，可从五类评审清单取得模板")
    config = plan["config"]
    support = "铜柱" if config["kind"] == "post" else "隔套"
    try:
        with file.open(encoding="utf-8-sig", newline="") as stream:
            rows = csv.DictReader(stream)
            if not set(CATALOG_COLUMNS) <= set(rows.fieldnames or []):
                raise ValueError("列名不匹配，请使用模板")
            for row in rows:
                category = row["类型"].strip()
                if category not in ("螺钉", support):
                    continue
                length = positive(row["长度或高度"])
                if category != "隔套" and positive(row["螺纹"].upper().strip().removeprefix("M")) != config["thread"]:
                    continue
                if category == "螺钉":
                    engagement = round(length-plan["hardware"]["grip"], 4)
                    if not config["minimum"] <= engagement < plan["hardware"]["depth"]:
                        continue
                    description = f'螺钉 M{config["thread"]:g} × {length:g} · 旋入 {engagement:g}'
                else:
                    if length != config["support"] or positive(row["外径"]) != config["outer"]:
                        continue
                    if category == "隔套" and positive(row["内径"]) != config["bore"]:
                        continue
                    if category == "铜柱" and positive(row["可用牙深"]) != config["depth"]:
                        continue
                    description = f'{category} Ø{config["outer"]:g} × {length:g}'
                code, source = row["订货号"].strip(), row["来源"].strip()
                if not source or not code:
                    raise ValueError("需要订货号与来源")
                matches.append(dict(category=category, code=code, source=source, length=length, description=description))
    except (OSError, ValueError, csv.Error, TypeError, AttributeError) as error:
        return dict(items=[], message=f"选型表需复核 · {error}")
    matches.sort(key=lambda item:(not item["code"].startswith("C"),item["category"],item["length"]))
    return dict(items=matches, message=f"选型表匹配 {len(matches)} 项，按尺寸初筛，库存和强度待核")


def write_reference(archive, data):
    import ezdxf
    from board_model import board_blank
    from build123d import Box, Cylinder, Pos, export_step
    plan = data["design"]
    board = data["board"]
    document = ezdxf.new("R2010", units=ezdxf.units.MM)
    space = document.modelspace()
    for layer, color in [("PCB", 3), ("HOLES", 1), ("CAVITY", 5), ("TOOL", 2), ("HEIGHT", 6)]:
        document.layers.add(layer, color=color)
    corner = board.get("cornerRadius", 0)
    if corner:
        left, back = map(min, zip(*board["outline"]))
        right, front = map(max, zip(*board["outline"]))
        bulge = math.tan(math.pi/8)
        edges = [(left+corner,back,0), (right-corner,back,bulge), (right,back+corner,0),
                 (right,front-corner,bulge), (right-corner,front,0), (left+corner,front,bulge),
                 (left,front-corner,0), (left,back+corner,bulge)]
        space.add_lwpolyline(edges, format="xyb", close=True, dxfattribs={"layer":"PCB"})
    else:
        space.add_lwpolyline(board["outline"][:-1], close=True, dxfattribs={"layer":"PCB"})
    left, back, right, front = plan["cavity"]
    space.add_lwpolyline([(left,back),(right,back),(right,front),(left,front)], close=True, dxfattribs={"layer":"CAVITY"})
    if plan["access"]:
        space.add_circle(data["axes"]["H3"], plan["access"]/2, dxfattribs={"layer":"TOOL"})
    for ref, item in plan["heights"].items():
        space.add_text(f'{ref} {item["height"]:g}', height=1, dxfattribs={"layer":"HEIGHT"}).set_placement(item["xy"])
    thickness = board["thickness"]
    bottom = plan["config"]["support"]
    shape = board_blank(board, bottom)
    for hole in plan["holes"]:
        radius = hole["diameter"]/2
        space.add_circle(hole["xy"], radius, dxfattribs={"layer":"HOLES"})
        shape -= Pos(*hole["xy"], bottom+thickness/2)*Cylinder(radius, thickness+2)
    envelope = Pos((left+right)/2,(back+front)/2,plan["inner"][2]/2)*Box(*plan["inner"])
    with TemporaryDirectory() as folder:
        drawing = Path(folder)/"reference.dxf"
        document.saveas(drawing)
        archive.write(drawing, "结构参考/板框与孔位.dxf")
        for part, name in [(shape, "简化板卡"), (envelope, "内腔空间包络")]:
            model = Path(folder)/"reference.step"
            if not export_step(part, model) or not model.is_file():
                raise ValueError("无法生成 STEP 参考文件")
            archive.write(model, f"结构参考/{name}.step")
