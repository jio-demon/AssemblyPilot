"""Offline edits to a new LCEDA project directory, with optional headless verification."""

import contextlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import shutil
import stat
import tempfile


def _bridge():
    module = Path(__file__).resolve().with_name("eda.py")
    if not module.is_file():
        module = module.parents[2] / "AssemblyPilot-R03/p0/eda.py"
    spec = importlib.util.spec_from_file_location("assemblypilot_eda", module)
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    return bridge


eda = _bridge()
MM = 0.0254
MATCH = 0.0001


def _mil(value):
    return round(value / MM, 5)


def _number(change, key):
    value = change.get(key)
    if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > 10000:
        raise ValueError(f"{key} 需要有限数值，绝对值不超过 10000 mm")
    return value


def _point(body, fields):
    return tuple(body[field] * MM for field in fields)


def _check_tree(root):
    for folder, dirs, files in os.walk(root, onerror=_raise_error):
        for name in dirs + files:
            item = Path(folder) / name
            info = item.lstat()
            if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                    or not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode))):
                raise ValueError(f"工程含链接或特殊文件，无法安全复制 · {item.name}")


def _raise_error(error):
    raise error


class _Log:
    def __init__(self, content, uuid):
        self.lines = content.splitlines(keepends=True)
        self.end = None
        self.ticket = 0
        self.records = {}
        self.footprints = {}
        self.updates = {}
        active = None
        for index, line in enumerate(self.lines):
            if not line.strip():
                continue
            header, raw = line.decode("utf-8-sig").rstrip("\r\n").removesuffix("|").split("||", 1)
            header = json.loads(header)
            kind, ticket = header["type"], header["ticket"]
            self.ticket = max(self.ticket, ticket)
            if kind == "DOCHEAD":
                if active is self.records:
                    self.end = index
                doc = json.loads(raw)
                active = None
                if doc["docType"] == "PCB" and doc["uuid"] == uuid:
                    active = self.records
                elif doc["docType"] == "FOOTPRINT":
                    active = self.footprints.setdefault(doc["uuid"], {})
            elif active is not None and (active is self.records or kind == "PAD"):
                key = kind, header["id"]
                previous = active.get(key)
                if previous and previous[0]["ticket"] >= ticket:
                    if previous[0]["ticket"] == ticket and previous[1] != (json.loads(raw) if raw else None):
                        raise ValueError("存在同票号冲突记录，需先在 EDA 中整理")
                    continue
                active[key] = header, json.loads(raw) if raw else None
        if active is self.records:
            self.end = len(self.lines)
        if self.end is None:
            raise ValueError("未找到目标 PCB 文档")

    def items(self, kind):
        for key, (_, body) in self.records.items():
            if key[0] == kind and body:
                yield key[1], body

    def edit(self, kind, identifier):
        key = kind, identifier
        body = self.records[key][1]
        if body.get("locked"):
            raise ValueError(f"不能移动已锁定的 {kind} · {identifier}")
        return self.updates.setdefault(key, body.copy())

    def translate(self, kind, identifier, fields, delta):
        body = self.edit(kind, identifier)
        for field, amount in zip(fields, delta):
            if amount:
                body[field] = _mil(body[field] * MM + amount)

    def encode(self):
        newline = b"\r\n" if self.lines[self.end - 1].endswith(b"\r\n") else b"\n"
        prefix = b"".join(self.lines[:self.end])
        if not prefix.endswith(b"\n"):
            prefix += newline
        entries = []
        for offset, (key, body) in enumerate(self.updates.items(), 1):
            header = dict(self.records[key][0], ticket=self.ticket + offset)
            row = "||".join(json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
                            for value in (header, body))
            entries.append(row.encode("utf8") + b"|" + newline)
        return prefix + b"".join(entries) + b"".join(self.lines[self.end:])


def _layout(log, board, changes):
    if not isinstance(changes, list) or not changes:
        raise ValueError("请提供非空变更列表")
    components = board["components"]
    holes = {item["id"]: item for item in board["holes"]}
    moved, seen, descriptions, diffs = {}, set(), [], []
    for change in changes:
        if not isinstance(change, dict) or change.get("kind") not in ("component", "hole", "outline"):
            raise ValueError("变更类型仅支持 component、hole、outline")
        kind = change["kind"]
        fields = {"outline": {"width", "height"}, "component": {"ref", "dx", "dy"}, "hole": {"id", "dx", "dy"}}
        if change.keys() - {"kind"} != fields[kind]:
            raise ValueError("PCB 变更字段不匹配")
        label = change.get("ref" if kind == "component" else "id") if kind != "outline" else "板框"
        if not isinstance(label, str) or not label or (kind, label) in seen:
            raise ValueError(f"变更目标缺失或重复 · {label}")
        seen.add((kind, label))
        if kind == "outline":
            size = [_number(change, field) for field in ("width", "height")]
            if min(size) <= 0 or math.dist(size, board["size"]) < 1e-6:
                raise ValueError("板框尺寸须为正且与原尺寸不同")
            identifier, outline = next((key, body) for key, body in log.items("POLY") if body["layerId"] == 11)
            low = list(map(min, zip(*board["outline"])))
            path = []
            axis = 0
            for value in outline["path"]:
                if value == "L":
                    path.append(value)
                else:
                    path.append(value if value * MM == low[axis] else _mil(low[axis] + size[axis]))
                    axis = 1 - axis
            log.edit("POLY", identifier)["path"] = path
            diffs.append(dict(kind=kind, label=label, before=board["size"], after=size))
            board["size"] = size
            descriptions.append(f"板框 {size[0]:g} × {size[1]:g} mm")
            continue
        delta = _number(change, "dx"), _number(change, "dy")
        if max(map(abs, delta)) < 1e-6:
            raise ValueError(f"{label} 平移量过小或为零")
        target = (components if kind == "component" else holes).get(label)
        if target is None:
            raise ValueError(f"未找到变更目标 · {label}")
        identifier = target["id"]
        if kind == "component":
            moved[identifier] = delta
            log.translate("COMPONENT", identifier, ("x", "y"), delta)
            for attr_id, attr in log.items("ATTR"):
                if attr.get("parentId") == identifier and attr.get("x") is not None and attr.get("y") is not None:
                    log.translate("ATTR", attr_id, ("x", "y"), delta)
        else:
            log.translate("PAD", identifier, ("centerX", "centerY"), delta)
        before = target["xy"]
        target["xy"] = [value + offset for value, offset in zip(before, delta)]
        diffs.append(dict(kind=kind, label=label, before=before, after=target["xy"]))
        descriptions.append(f"{label} 平移 ({delta[0]:+g}, {delta[1]:+g}) mm")
    return moved, descriptions, diffs


def _pad_nets(log):
    nets = {}
    for identifier, data in log.items("PAD_NET"):
        tag, owner, number, pad_id = json.loads(identifier)
        if tag != "PAD_NET" or (owner, pad_id) in nets:
            raise ValueError("焊盘网络标识不明确")
        nets[owner, pad_id] = number, data["padNet"]
    return nets


def _pads(log, moved, nets):
    footprints = {attr["parentId"]: attr["value"] for _, attr in log.items("ATTR") if attr["key"] == "Footprint"}
    for owner, component in log.items("COMPONENT"):
        library = log.footprints.get(footprints.get(owner))
        if not library or component["layerId"] != 1 or component["angle"] != 0 or component.get("pinSwap"):
            raise ValueError("局部重连要求内嵌封装、顶层零旋转且无引脚交换")
        origin = _point(component, ("x", "y"))
        for (_, pad_id), (_, pad) in library.items():
            if not pad:
                continue
            number, net = nets.pop((owner, pad_id), (pad["num"], ""))
            if str(number) != str(pad["num"]) or pad.get("padOffsetX") or pad.get("padOffsetY"):
                raise ValueError("焊盘编号或偏移不受支持")
            shape = pad["defaultPad"]
            if (pad["layerId"] not in (1, 12) or shape["padType"] != "ELLIPSE"
                    or shape["width"] != shape["height"] or pad.get("specialPad")):
                raise ValueError("局部校验仅支持普通圆焊盘")
            local = _point(pad, ("centerX", "centerY"))
            center = tuple(value + offset for value, offset in zip(origin, local))
            yield owner, center, shape["width"] * MM / 2, net, pad["layerId"], moved.get(owner)
    if nets:
        raise ValueError("有焊盘网络未匹配到封装")


def _distance(point, start, end):
    vector = tuple(last - first for first, last in zip(start, end))
    length2 = sum(value * value for value in vector)
    if not length2:
        return math.dist(point, start)
    ratio = sum((value - first) * step for value, first, step in zip(point, start, vector)) / length2
    ratio = min(1, max(0, ratio))
    return math.dist(point, [first + ratio * step for first, step in zip(start, vector)])


def _touches(first, second, start, end, distance):
    def side(origin, target, point):
        return ((target[0] - origin[0]) * (point[1] - origin[1])
                - (target[1] - origin[1]) * (point[0] - origin[0]))
    if (side(first, second, start) * side(first, second, end) < 0
            and side(start, end, first) * side(start, end, second) < 0):
        return True
    return min(_distance(first, start, end), _distance(second, start, end),
               _distance(start, first, second), _distance(end, first, second)) <= distance


ENDS = (("startX", "startY"), ("endX", "endY"))


def _reconnect(log, pads):
    lines = list(log.items("LINE"))
    changed = set()
    for owner, center, radius, net, layer, delta in pads:
        if not delta or not net:
            continue
        matched = False
        for identifier, line in lines:
            if line["netName"] != net or layer not in (12, line["layerId"]):
                continue
            if line["layerId"] not in (1, 2):
                raise ValueError("局部重连仅支持顶层与底层直线")
            start, end = [_point(line, fields) for fields in ENDS]
            if min(math.dist(center, start), math.dist(center, end)) > MATCH:
                if _distance(center, start, end) < radius + line["width"] * MM / 2:
                    raise ValueError(f"{net} 走线穿过焊盘或偏心连接，不能安全重连")
                continue
            for fields, position in zip(ENDS, (start, end)):
                if math.dist(position, center) <= MATCH:
                    if (identifier, fields) in changed:
                        raise ValueError("同一线端对应多个焊盘")
                    log.translate("LINE", identifier, fields, delta)
                    changed.add((identifier, fields))
                    matched = True
        if not matched:
            raise ValueError(f"{net} 未找到同层同网络焊盘中心线端 · {owner}")
    if not changed:
        raise ValueError("未找到可局部重连的走线")
    return len(changed)


def _check_connections(segments, pads):
    for original, current, radius, net, layer in segments:
        if original == current:
            continue
        for before, after, size, signal, face in segments:
            if layer != face:
                continue
            connected = _touches(*current, *after, radius + size)
            if net != signal and connected:
                raise ValueError(f"局部重连会使 {net} 与 {signal} 相交")
            if net == signal and not connected and _touches(*original, *before, radius + size):
                raise ValueError(f"局部重连会断开 {net} 的分支")
        for _, center, size, signal, face, delta in pads:
            if net != signal or face not in (12, layer) or delta:
                continue
            if _distance(center, *original) <= radius + size < _distance(center, *current):
                raise ValueError(f"局部重连会断开 {net} 的其他焊盘")


def _validate(log, board, pads, routed):
    low = list(map(min, zip(*board["outline"])))
    high = [value + length for value, length in zip(low, board["size"])]

    def inside(point, radius, label):
        if not all(first + radius <= value <= last - radius for first, value, last in zip(low, point, high)):
            raise ValueError(f"{label} 超出板框")

    centers = set()
    for ref, item in board["components"].items():
        inside(item["xy"], 0, ref)
        center = tuple(round(value, 5) for value in item["xy"])
        if center in centers:
            raise ValueError(f"{ref} 与其他器件中心重合")
        centers.add(center)
    circles = []
    for hole in board["holes"]:
        center, radius = hole["xy"], hole["diameter"] / 2
        inside(center, radius, hole["id"])
        if any(math.dist(center, item["xy"]) <= radius for item in board["components"].values()):
            raise ValueError("安装孔覆盖器件中心")
        circles.append((center, radius, "", 12, True))
    for _, center, radius, net, layer, delta in pads:
        if delta:
            center = [value + shift for value, shift in zip(center, delta)]
        inside(center, radius, net or "焊盘")
        circles.append((center, radius, net, layer, bool(delta)))
    for index, (center, radius, net, layer, check) in enumerate(circles):
        if check and any(math.dist(center, other[0]) <= radius + other[1]
                         for offset, other in enumerate(circles) if offset != index):
            raise ValueError("安装孔或焊盘重叠")
    segments = []
    for identifier, original in log.items("LINE"):
        line = log.updates.get(("LINE", identifier), original)
        start, end = [_point(line, fields) for fields in ENDS]
        radius = line["width"] * MM / 2
        net, layer = line["netName"], line["layerId"]
        if layer not in (1, 2):
            continue
        inside(start, radius, net or "走线")
        inside(end, radius, net or "走线")
        changed = line is not original
        if changed and math.dist(start, end) < MATCH:
            raise ValueError("局部重连会产生零长度走线")
        for center, size, signal, face, check in circles:
            if (check or changed) and face in (12, layer) and (not signal or signal != net):
                if _distance(center, start, end) <= size + radius:
                    raise ValueError(f"{net} 走线与安装孔或异网焊盘相交")
        if routed:
            before = tuple(_point(original, fields) for fields in ENDS) if changed else (start, end)
            segments.append((before, (start, end), radius, net, layer))
    if routed:
        _check_connections(segments, pads)


def _project_path(project):
    project = Path(project)
    if project.is_symlink() or project.suffix.lower() != ".eprj3" or not project.is_file():
        raise ValueError("需要本地 .eprj3 工程文件")
    project = project.resolve(strict=True)
    if project.parent == project.parent.parent or len(list(project.parent.glob("*.eprj3"))) != 1:
        raise ValueError("请使用仅含一个 .eprj3 的独立工程目录")
    _check_tree(project.parent)
    return project


def _plan(project, changes, mode, result):
    board = eda.read_design(project)
    pcb = next((project.parent / "pcb").glob("*.epcb2"))
    relative = pcb.relative_to(project.parent)
    log = _Log(pcb.read_bytes(), board["uuid"])
    if any(body["path"][:1] == ["R"] for _, body in log.items("POLY") if body["layerId"] == 11):
        raise ValueError("R 类型矩形板框仅支持建模，暂不支持 PCB 副本变更")
    if any(first[0] != last[0] and first[1] != last[1]
           for first, last in zip(board["outline"], board["outline"][1:])):
        raise ValueError("仅支持轴对齐的矩形板框")
    moved, descriptions, diffs = _layout(log, board, changes)
    warnings = ["独立丝印、坐标表、STEP、历史回读及制造资料未更新，请按新板复核"]
    for diff in diffs:
        for key in ("before", "after"):
            diff[key] = [round(value, 5) for value in diff[key]]
    result.update(changes=descriptions, diffs=diffs, warnings=warnings, source=board["source"])
    try:
        nets = _pad_nets(log)
        result["affectedNets"] = sorted({net for (owner, _), (_, net) in nets.items()
                                         if owner in moved and isinstance(net, str) and net})
        pads = list(_pads(log, moved, nets))
    except (ValueError, TypeError, KeyError) as error:
        if mode == "route" and moved:
            raise ValueError(f"无法定位重连焊盘 · {error}") from error
        pads = []
        warnings.append("未能完整解析封装，未校验器件焊盘")
    count = 0
    if moved and mode == "route":
        if any(body and (kind in ("VIA", "ARC", "POUR", "REGION", "FILL")
                         or (kind == "PAD" and body.get("plated"))
                         or (kind == "POLY" and body.get("layerId") in (1, 2)))
               for (kind, _), (_, body) in log.records.items()):
            raise ValueError("含过孔、独立镀孔、圆弧或铜区的工程暂不支持局部重连")
        count = _reconnect(log, pads)
    elif moved:
        warnings.append("布局模式保留原走线，移动器件可能断网，须重新布线并检查")
    _validate(log, board, pads, count)
    disconnected = set()
    for _, center, radius, net, layer, delta in pads:
        if not delta or not net:
            continue
        point = [value + shift for value, shift in zip(center, delta)]
        traces = [log.updates.get(("LINE", identifier), body) for identifier, body in log.items("LINE")
                  if body["netName"] == net and layer in (12, body["layerId"])]
        if not any(_distance(point, *[_point(line, fields) for fields in ENDS]) <= radius + line["width"] * MM / 2
                   for line in traces):
            disconnected.add(net)
    result["disconnected"] = sorted(disconnected)
    if disconnected:
        warnings.append("移动焊盘未接触同网直线 · " + "、".join(sorted(disconnected)))
    if eda.source_files(project) != board["source"]:
        raise ValueError("读取期间工程已变化，请重新预览")
    result.update(summary="；".join(descriptions), reconnected=count, size=board["size"],
                  components=board["components"], holes=board["holes"])
    return log, board, relative


def _new_result():
    return dict(issues=[], affectedNets=[], drc=None, drcStatus="未检查", release=False)


def _failure(error, result):
    message = str(error).strip() or type(error).__name__
    return dict(result, summary="PCB 变更失败 · " + message, issues=[message], path="")


def preview(project, changes):
    """Inspect the proposed layout without writing files or calling the client."""
    result = _new_result()
    try:
        _plan(_project_path(project), changes, "preview", result)
        result["summary"] += " · 客户端 DRC 未检查"
        return result
    except Exception as error:
        result["affectedNets"] = []
        return _failure(error, result)


def _verify(project, expected, relative, log):
    actual = eda.read_design(project)
    if (actual["uuid"] != expected["uuid"] or actual["layers_mm"] != expected["layers_mm"]
            or math.dist(actual["size"], expected["size"]) > 1e-6
            or actual["components"].keys() != expected["components"].keys()
            or len(actual["holes"]) != len(expected["holes"])):
        raise ValueError("副本板框、叠层或对象数量校验失败")
    for ref, item in expected["components"].items():
        other = actual["components"][ref]
        if (any(other[key] != item[key] for key in ("id", "layer", "angle"))
                or math.dist(other["xy"], item["xy"]) > 1e-6):
            raise ValueError(f"副本器件校验失败 · {ref}")
    holes = {hole["id"]: hole for hole in actual["holes"]}
    for hole in expected["holes"]:
        other = holes[hole["id"]]
        if other["diameter"] != hole["diameter"] or math.dist(other["xy"], hole["xy"]) > 1e-6:
            raise ValueError("副本孔位校验失败")
    saved = _Log((project.parent / relative).read_bytes(), actual["uuid"])
    if saved.records.keys() != log.records.keys() or any(
            saved.records[key][1] != log.updates.get(key, body) for key, (_, body) in log.records.items()):
        raise ValueError("副本图元或走线与预期不符")
    return actual


def _client_check(project, board, output, executable, result):
    result["drcStatus"] = "回读失败"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            eda.capture(project, output, executable)
    finally:
        if (output / "capture.json").is_file():
            result["details"] = json.loads((output / "capture.json").read_text(encoding="utf-8-sig")).get("details", {})
    capture = json.loads((output / "capture.json").read_text(encoding="utf-8-sig"))
    if set(result["affectedNets"]) - set(capture["nets"]):
        raise ValueError("客户端回读缺少变更涉及的网络")
    baseline = project.parent/"reports/capture.json"
    if baseline.is_file():
        original = json.loads(baseline.read_text(encoding="utf-8-sig"))
        if original.get("source")==result["source"] and original.get("uuid")==board["uuid"]:
            if set(capture["nets"])!=set(original.get("nets",[])):
                raise ValueError("客户端回读网络清单发生变化")
            def violations(report):
                return {json.dumps(item,sort_keys=True,ensure_ascii=False) for item in (report.get("details") or {}).get("violations",[])}
            result["newViolations"] = [json.loads(row) for row in sorted(violations(capture)-violations(original))]
    if (capture["uuid"] != board["uuid"] or capture["source"] != board["source"]
            or capture["step_hash"] != eda.digest(output / "eda.step")):
        raise ValueError("客户端回读与副本版本不一致")
    if capture.get("drc") is False:
        result.update(drc=False, drcStatus="未通过")
        raise ValueError("客户端 DRC 未通过，未保存副本，请查看 details 中的检查明细")
    if capture.get("drc") is not True:
        raise ValueError("客户端未返回有效 DRC 结果")
    remaining = board["components"].copy()
    for ref, left, bottom, layer, angle in capture["parts"]:
        item = remaining.pop(ref, None)
        if (not item or layer != item["layer"] or angle != item["angle"]
                or not math.dist((left * MM, bottom * MM), item["xy"]) < .005):
            raise ValueError(f"客户端回读器件不一致 · {ref}")
    holes = board["holes"].copy()
    for left, bottom, shape in capture["pads"]:
        if shape[0] != "ROUND":
            continue
        match = next((item for item in holes if abs(shape[1] * MM - item["diameter"]) < .005
                      and math.dist((left * MM, bottom * MM), item["xy"]) < .005), None)
        if not match:
            raise ValueError("客户端回读孔位不一致")
        holes.remove(match)
    if remaining or holes:
        raise ValueError("客户端回读缺少器件或孔位")
    result.update(drc=True, drcStatus="通过")


def apply_copy(project, changes, mode, destination, executable=None):
    """Publish a verified new directory. On failure path is empty and issues explain why."""
    result = _new_result()
    try:
        if mode not in ("layout", "route"):
            raise ValueError("模式应为 layout 或 route")
        project = _project_path(project)
        destination = Path(destination)
        if os.path.lexists(destination) or not destination.name or destination.name == "..":
            raise ValueError("目标目录必须是尚不存在的新目录")
        destination = destination.parent.resolve(strict=True) / destination.name
        if destination.is_relative_to(project.parent) or not destination.parent.is_dir():
            raise ValueError("目标目录必须位于原工程之外的已有目录中")
        if executable is not None:
            executable = Path(executable).resolve(strict=True)
            if not executable.is_file() or executable.name.lower() != "lceda-pro.exe":
                raise ValueError("请指定可信的 lceda-pro.exe")
        log, board, relative = _plan(project, changes, mode, result)
        with tempfile.TemporaryDirectory(prefix="ap-pcb-", dir=destination.parent) as temporary:
            folder = Path(temporary) / "copy"
            shutil.copytree(project.parent, folder, symlinks=True)
            _check_tree(folder)
            copied = folder / project.name
            if eda.source_files(copied) != board["source"]:
                raise ValueError("复制期间工程已变化，请重新预览")
            (folder / relative).write_bytes(log.encode())
            actual = _verify(copied, board, relative, log)
            for model in folder.iterdir():
                if model.suffix.lower() in (".step", ".stp") and model.stem.lower() in (copied.stem.lower(), copied.stem.lower()+"-pcba"):
                    model.rename(model.with_name("原版待复核-"+model.name))
            if executable is not None:
                output = Path(temporary) / "capture"
                _client_check(copied, actual, output, executable, result)
                shutil.copytree(output, folder / "reports", dirs_exist_ok=True)
            if eda.source_files(project) != board["source"] or eda.source_files(copied) != actual["source"]:
                raise ValueError("校验期间工程或副本已变化，请重新预览")
            if os.path.lexists(destination):
                raise ValueError("目标目录已存在，未覆盖")
            folder.rename(destination)
        status = "客户端 DRC " + result["drcStatus"]
        routing = f"局部重连 {result['reconnected']} 个线端" if result["reconnected"] else "原走线保留"
        result.update(path=str(destination / project.name), mode=mode, copySource=actual["source"],
                      summary=f"评审副本已保存 · {result['summary']} · {routing} · {status}")
        return result
    except Exception as error:
        return _failure(error, result)
