import json
import math
import re
from pathlib import Path

from analysis import digest


def enrich(project, board, bom, parts):
    documents = {}
    active = None
    with next((project.parent/"pcb").glob("*.epcb2")).open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not line.strip():
                continue
            header, value = line.rstrip().removesuffix("|").split("||", 1)
            meta = json.loads(header)
            kind = meta["type"]
            if kind == "DOCHEAD":
                doc = json.loads(value)
                active = documents.setdefault(doc["uuid"], {}) if doc["docType"] in ("FOOTPRINT", "PCB") else None
            elif active is not None and kind in ("META", "ATTR", "COMPONENT", "PAD_NET", "PAD"):
                key = kind, meta["id"]
                if key not in active or active[key][0] < meta["ticket"]:
                    active[key] = meta["ticket"], json.loads(value) if value else None
    attributes, nets, devices = {}, {}, {}
    for (kind, ident), (_, record) in documents[board["uuid"]].items():
        if not record:
            continue
        if kind == "ATTR":
            attributes.setdefault(record.get("parentId"), {})[record["key"]] = record.get("value")
        if kind == "PAD_NET":
            key = json.loads(ident)
            nets.setdefault(key[1], {})[str(key[2])] = record.get("padNet")
        if kind == "COMPONENT":
            devices[ident] = record
    materials = {ref:row for row in bom for ref in row["refs"]}
    for ref, item in list(board["components"].items()):
        ident = item["id"]
        attrs = attributes.get(ident, {})
        device = devices.get(ident, {})
        name = str((device.get("attrs") or {}).get("DeviceName") or "")
        if name.startswith("{"):
            try:
                name = json.loads(name).get("name", "")
            except ValueError:
                name = ""
        pads = []
        angle = math.radians(item["angle"])
        footprint = documents.get(attrs.get("Footprint"), {})
        title = (footprint.get(("META","META"), (0,None))[1] or {}).get("title") or ""
        for (kind, _), (_, pad) in footprint.items():
            if kind != "PAD" or not pad:
                continue
            horizontal = pad["centerX"]*.0254
            vertical = pad["centerY"]*.0254
            if item["layer"] == 2:
                horizontal *= -1
            point = [item["xy"][0]+horizontal*math.cos(angle)-vertical*math.sin(angle),
                     item["xy"][1]+horizontal*math.sin(angle)+vertical*math.cos(angle)]
            number = str(pad.get("num", ""))
            pads.append(dict(pin=number, xy=[round(coord, 5) for coord in point],
                             net=nets.get(ident, {}).get(number), drill=(pad.get("hole") or {}).get("width", 0)*.0254))
        item.update(footprint=title or parts.get(ref) or name or attrs.get("Footprint", ""), device=name, pads=pads,
                    binding=next((attrs[key] for key in ("3D Model","3DModel","3D Model Title") if attrs.get(key)),None),
                    nets=nets.get(ident, {}), locked=bool(device.get("locked")), material=materials.get(ref, {}))
        if title.upper().startswith("JLC-QRCODE-") and not pads and not item["binding"]:
            board.setdefault("markings", {})[ref] = board["components"].pop(ref)
    return board


def number(value, minimum=.05, maximum=1000):
    if type(value) not in (int, float) or not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f"参数必须在 {minimum} 至 {maximum} 之间")
    return float(value)


def outline(board):
    coords = list(zip(*board["outline"]))
    return [sum((min(axis), max(axis)))/2 for axis in coords]


def real_parts(data):
    from intake import load_step
    result, notes = {}, []
    filename = data["paths"].get("pcba")
    if not filename or not Path(filename).is_file():
        return result, notes
    board = data["board"]
    try:
        shape = load_step(Path(filename), data["hashes"]["pcba"])
        nodes = list(shape.children) or [shape]
        width, depth = board["size"]
        center = outline(board)
        bases = [node for node in nodes if node.label.upper().startswith(("PCB","BOARD~")) and node.solids() and
                 all(abs(actual-wanted) < .15 for actual, wanted in
                     zip(node.bounding_box().size, (width, depth, board["thickness"])))]
        if len(bases) != 1:
            return {}, ["STEP 未找到唯一匹配的 PCB 基准，已保留原件并改为参数草稿"]
        bounds = bases[0].bounding_box()
        if math.dist(list(bounds.center())[:2], center) > .15:
            return {}, ["STEP 与 PCB 平面原点不一致，请重新配准"]
        result["PCB"] = bases[0]
        if abs(bounds.size.Z-board["thickness"]) > .01:
            notes.append(f"板厚采用 STEP 实测 {bounds.size.Z:.3f} mm，工程叠层为 {board['thickness']:.3f} mm，请核对")
        indexed = {}
        for node in nodes:
            indexed.setdefault(node.label.split("~",1)[0], []).append(node)
        for ref, component in board["components"].items():
            matches = [node for node in indexed.get(ref, ()) if node.solids()]
            if len(matches) != 1:
                continue
            box = matches[0].bounding_box()
            correct_side = box.min.Z<bounds.min.Z if component["layer"]==2 else box.max.Z>bounds.max.Z
            if correct_side and all(low-.3 <= coord <= high+.3 for coord, low, high in zip(component["xy"], box.min, box.max)):
                result[ref] = matches[0]
            else:
                notes.append(f"{ref} · STEP 原点或安装面偏离，已改用参数草稿")
    except Exception as error:
        notes.append("STEP 读取失败 · "+str(error)[:160])
    return result, notes


def estimate(ref, item):
    footprint = item.get("footprint","").upper()
    package = re.match(r"^(?:R|C|L|F|LED)(0201|0402|0603|0805|1206)(?:$|[-_])", footprint)
    if package:
        length, breadth = {"0201":(.6,.3), "0402":(1,.5), "0603":(1.6,.8),
                           "0805":(2,1.25), "1206":(3.2,1.6)}[package[1]]
        return [length, breadth, breadth]
    dimensions = re.search(r"(?:^|[-_])L(\d+(?:\.\d+)?)-W(\d+(?:\.\d+)?)(?:-H(\d+(?:\.\d+)?))?(?=$|[-_])", footprint)
    if dimensions:
        length, breadth, height = dimensions.groups()
        return [float(length), float(breadth), float(height) if height else
                .6 if footprint.startswith("LED") else 5 if ref.startswith("SW") else 2]
    if ref.startswith(("SW", "KEY")):
        return [6, 6, 5]
    if ref.startswith(("J", "CN", "P")) and item["pads"]:
        ranges = [max(axis)-min(axis)+2.54 for axis in zip(*(pad["xy"] for pad in item["pads"]))]
        if round(item["angle"]) % 180 == 90:
            ranges.reverse()
        return ranges+[8.5]
    return {"R":[3.2, 1.6, 1], "C":[3.2, 1.6, 2], "U":[6, 6, 2], "D":[2, 2, 1.5]}.get(ref[:1], [5, 5, 5])


def board_blank(board, bottom):
    from build123d import Box, Pos, Axis, fillet
    thickness = number(board["thickness"], .05, 30)
    blank = Box(*board["size"], thickness)
    radius = board.get("cornerRadius", 0)
    if radius:
        blank = fillet(blank.edges().filter_by(Axis.Z), radius)
    return Pos(*outline(board), bottom+thickness/2)*blank


def pcba(data, params, stand, replacements, check=lambda: None, matched=None, bounds=None):
    from build123d import Box, Cylinder, Pos, Rot
    from intake import load_step
    board = data["board"]
    thickness = number(board["thickness"], .05, 30)
    original, notes = real_parts(data) if matched is None else matched
    notes = list(notes)
    boxes = {}
    if board.get("markings"):
        notes.append("板面二维码标记，不生成占位实体 · "+"、".join(board["markings"]))
    nodes, evidence = {}, {}
    if "PCB" in original:
        shift = stand-original["PCB"].bounding_box().min.Z
        base = Pos(0, 0, shift)*original["PCB"]
        thickness = base.bounding_box().size.Z
    else:
        base = board_blank(board, stand)
        for hole in board["holes"]:
            base -= Pos(*hole["xy"], stand+thickness/2)*Cylinder(hole["diameter"]/2, thickness+1)
    nodes["PCB_"+data["name"]] = base
    if bounds is not None:
        bounds["PCB_"+data["name"]] = base.bounding_box()
    for ref, item in board["components"].items():
        check()
        bottom = item["layer"] == 2
        local = None
        face = stand if bottom else stand+thickness
        source = data["models"].get(ref, {}).get("source", "")
        uncertain = True
        if ref in replacements:
            path = Path(replacements[ref])
            entity = load_step(path, digest(path))
            box = entity.bounding_box()
            entity = Pos(-box.center().X, -box.center().Y, -box.min.Z)*entity
            entity = Pos(*item["xy"], face)*Rot(180 if bottom else 0, 0, item["angle"])*entity
            source = "手动 STEP · 中心对齐，方向待确认"
        elif ref in original and ref not in params["sizes"]:
            entity = Pos(0, 0, shift)*original[ref]
            source = "工程 STEP · "+(source or "位号匹配，料号待核对")
        else:
            sizes = params["sizes"].get(ref, estimate(ref, item))
            length, breadth, height = [number(value) for value in sizes]
            if ref not in params["sizes"]:
                height = number(data["options"].get("heights", {}).get(ref, {}).get("height")
                                or data["models"].get(ref, {}).get("height_mm") or height)
            local = [length,breadth,height]
            key = tuple(local)
            if key not in boxes:
                boxes[key] = Box(*local)
            entity = Pos(*item["xy"], face+(-height if bottom else height)/2)*Rot(0, 0, item["angle"])*boxes[key]
            if "HDR" in item["footprint"].upper() and item["pads"] and height>3 and ref not in params["sizes"]:
                direction = -1 if bottom else 1
                entity = Pos(*item["xy"], face+direction*1.25)*Rot(0, 0, item["angle"])*Box(length,breadth,2.5)
                for pad in item["pads"]:
                    entity += Pos(*pad["xy"],face+direction*(height+2.5)/2)*Rot(0,0,item["angle"])*Box(.64,.64,height-2.5)
            source = "参数模型 · "+params["sources"].get(ref, "封装估算")[:100]
        if item["layer"] not in (1, 2):
            notes.append(f"{ref} · 非标准安装层，方向待复核")
        if ref in params["confirmed"]:
            uncertain = False
            source += " · 用户确认"
        box = entity.bounding_box()
        if bounds is not None:
            bounds[ref] = box
        if local is None:
            if item["angle"] % 90 == 0:
                local = list(box.size)
                if item["angle"] % 180:
                    local[0], local[1] = local[1], local[0]
            else:
                local = list((Rot(0,0,-item["angle"])*entity).bounding_box().size)
        evidence[ref] = dict(source=source, review=uncertain, size=[round(value, 4) for value in box.size],
                             localSize=[round(value,4) for value in local],
                             xy=item["xy"], pins=len(item["pads"]), layer=item["layer"])
        nodes[ref] = entity
    return nodes, evidence, notes
