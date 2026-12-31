import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

import build123d as cad
from analysis import mesh_parts
from contour import checked, default_params, housing, number, pcb, profile, switches
from eda import read_design


def digest(content):
    return hashlib.sha256(content).hexdigest()


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2).encode()


def ensure(valid, message="便携工程不完整或格式不匹配"):
    if not valid:
        raise ValueError(message)


def step_bytes(shape, name):
    with TemporaryDirectory() as folder:
        path = Path(folder)/"part.step"
        shape.label = name
        ensure(cad.export_step(shape, path), "STEP 导出失败")
        return path.read_bytes()


def import_bytes(content):
    with TemporaryDirectory() as folder:
        path = Path(folder)/"part.step"
        path.write_bytes(content)
        return cad.import_step(path)


def bundle(path, files):
    with TemporaryDirectory(dir=path.parent) as folder:
        temp = Path(folder)/"out.zip"
        with ZipFile(temp, "w", ZIP_DEFLATED, compresslevel=3) as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        os.replace(temp, path)


def identifier(name):
    ensure(re.fullmatch(r"[\w-]{1,60}", name) and name not in ("Base", "Lid", "PCB"),
           "零件编号请使用字母、数字、汉字、下划线或连字符，避免保留名")
    return name


def positive_overlap(first, second):
    return all(min(high, right)-max(low, left) > .0005
               for low, high, left, right in zip(first.min, first.max, second.min, second.max))


class Project:
    def __init__(self, cancel):
        self.cancel = cancel
        self.assets = {}
        self.parts = {}
        self.models = {}
        self.mode = "board"
        self.shell = {}
        self.depth = None
        self.report = None

    def load(self, path):
        if path.suffix.lower() == ".apilot":
            self.restore(path)
            return
        ensure(path.suffix.lower() == ".eprj3")
        docs = list((path.parent/"pcb").glob("*.epcb2"))
        ensure(len(docs) == 1, "工程需唯一 PCB 文件")
        self.assets = {"eda/project.eprj3": path.read_bytes(), "eda/pcb/board.epcb2": docs[0].read_bytes()}
        for item in (path.parent/"sch").glob("*/*"):
            if item.suffix in (".esch2", ".ecfg") and item.is_file():
                self.assets["eda/"+item.relative_to(path.parent).as_posix()] = item.read_bytes()
        self.read_board()
        self.assets["board/PCB.step"] = step_bytes(self.plate, "PCB")

    def read_board(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"pcb").mkdir()
            for key in ("project.eprj3", "pcb/board.epcb2"):
                (root/key).write_bytes(self.assets["eda/"+key])
            self.board = read_design(root/"project.eprj3", profile)
        self.plate = pcb(self.board)
        self.params = default_params(self.board)

    def electronics(self, content):
        assembly = import_bytes(content)
        models = {}
        for item in assembly.children or [assembly]:
            key = identifier(item.label)
            ensure(key not in models and key not in self.parts and item.is_valid and item.solids(),
                   "器件编号重复或不是有效实体")
            models[key] = item
        ensure(0 < len(models) <= 120, "需要 1–120 个器件组，不含 PCB")
        self.models = models
        self.assets["board/components.step"] = content
        self.mode, self.shell, self.depth = "board", {}, None
        self.report = None

    def import_parts(self, paths, replace=None):
        ensure(0 < len(paths) <= 32 and (not replace or replace in self.parts and len(paths) == 1))
        updates = {}
        for path in paths:
            self.cancel()
            name = replace or identifier(path.stem)
            ensure(name not in updates and name not in self.models, "重复编号")
            content = path.read_bytes()
            shape = checked(import_bytes(content))
            role = {"A": "lid", "B": "base", "C": "shield", "K": "key"}.get(name[:1], "detail")
            info = self.parts.get(name, dict(role=role, xyz=[0, 0, 0], file=f"parts/{name}.step"))
            updates[name] = (shape, info, content)
        if not replace:
            for item in self.parts.values():
                self.assets.pop(item["file"])
            self.parts = {}
            self.shapes = {}
        for name, (shape, info, content) in updates.items():
            self.assets[info["file"]] = content
            self.parts[name] = info
            self.shapes[name] = shape
        self.activate("custom")

    def activate(self, mode, params=None):
        ensure(mode in ("custom", "auto", "board"))
        params = self.params if params is None else params
        ensure(params.keys() == self.params.keys())
        depth, shell = None, {}
        if mode == "custom":
            ensure(self.parts, "请先导入定制壳 STEP 分件")
            shell = {key: cad.Pos(*info["xyz"])*self.shapes[key] for key, info in self.parts.items()}
        elif mode == "auto":
            shell, depth = housing(self.board, self.models, params)
        self.mode, self.params, self.shell, self.depth = mode, params, shell, depth
        self.report = None

    def edit(self, key, role, xyz):
        ensure(key in self.parts and self.mode == "custom" and len(xyz) == 3)
        ensure(role in ("base", "lid", "shield", "key", "detail"))
        self.parts[key].update(role=role, xyz=[number(value, -1000, 1000) for value in xyz])
        self.activate("custom")

    def active(self):
        return {"PCB": self.plate, **self.models, **self.shell}

    def role(self, name):
        if name in self.shell:
            return self.parts[name]["role"] if self.mode == "custom" else name.lower()
        return "board" if name == "PCB" else "component"

    def verify(self):
        self.report = None
        ensure(self.shell, "请先生成或导入外壳")
        shapes = self.active()
        roles = {self.role(key) for key in self.shell}
        ensure({"lid", "base"} <= roles, "请指定上盖与底壳角色")
        bounds = {key: part.bounding_box() for key, part in shapes.items()}
        checks, hits = 0, []
        items = list(shapes.items())
        for index, (first, shape) in enumerate(items):
            for second, other in items[index+1:]:
                if not positive_overlap(bounds[first], bounds[second]):
                    continue
                self.cancel()
                checks += 1
                common = [solid for solid in shape.intersect(other) if getattr(solid, "volume", 0) > 0]
                volume = sum(solid.volume for solid in common)
                if volume > .0001:
                    hits.append(dict(pair=[first, second], volume=round(volume, 6),
                                     points=[list(piece.bounding_box().center()) for solid in common for piece in solid.solids()]))
        self.report = dict(mode=self.mode, count=len(items), checks=checks, hits=hits,
                           scope="静态实体相交；包围盒重叠 >0.0005 mm，报告 >0.0001 mm³。不含线束、公差链及动态装配。")
        return self.report

    def save(self, path):
        ensure(path.suffix.lower() == ".apilot")
        ensure(len(self.assets) <= 150 and sum(map(len, self.assets.values())) <= 128*1024**2, "文件超限")
        files = {key: digest(content) for key, content in self.assets.items()}
        manifest = dict(format="assemblypilot/contour-1", units="mm", mode=self.mode, params=self.params,
                        parts=self.parts, files=files)
        bundle(path, {**self.assets, "manifest.json": encode(manifest)})

    def restore(self, path):
        with ZipFile(path) as archive:
            names = archive.namelist()
            ensure(len(names) == len(set(names)) <= 151 and sum(item.file_size for item in archive.infolist()) <= 129*1024**2)
            manifest = json.loads(archive.read("manifest.json"))
            ensure(manifest["format"] == "assemblypilot/contour-1" and manifest["units"] == "mm")
            files = manifest["files"]
            ensure(set(names) == set(files) | {"manifest.json"})
            for name, signature in files.items():
                ensure(name in ("eda/project.eprj3", "eda/pcb/board.epcb2", "board/PCB.step", "board/components.step")
                       or re.fullmatch(r"eda/sch/[\w -]+/[\w -]+\.(esch2|ecfg)|parts/[\w-]+\.step", name))
                content = archive.read(name)
                ensure(digest(content) == signature, "资源校验失败："+name)
                self.assets[name] = content
        self.read_board()
        ensure(abs(checked(import_bytes(self.assets["board/PCB.step"])).volume-self.plate.volume) < .001,
               "板体与 EDA 不一致")
        if "board/components.step" in self.assets:
            self.electronics(self.assets["board/components.step"])
        self.shapes = {}
        for key, info in manifest["parts"].items():
            self.cancel()
            ensure(info["file"] == f"parts/{identifier(key)}.step" and key not in self.models)
            self.shapes[key] = checked(import_bytes(self.assets[info["file"]]))
            self.parts[key] = info
        ensure({info["file"] for info in self.parts.values()} == {key for key in files if key.startswith("parts/")})
        if self.parts:
            self.mode = "custom"
            for key, info in self.parts.items():
                self.edit(key, info["role"], info["xyz"])
        self.activate(manifest["mode"], manifest["params"])

    def export(self, path):
        ensure(path.suffix.lower() == ".zip" and self.report and not self.report["hits"], "需先复验并排除干涉")
        files = {"report.json": encode(self.report), "board/PCB.step": self.assets["board/PCB.step"]}
        if self.models:
            files["board/components.step"] = self.assets["board/components.step"]
        for key, shape in self.shell.items():
            self.cancel()
            files["case/"+key+".step"] = step_bytes(shape, key)
        files["assembly.json"] = encode({key: self.role(key) for key in self.active()})
        bundle(path, files)

    def preview(self):
        meshes = mesh_parts(self.active().items(), self.cancel, 500000)
        for item in meshes:
            item["role"] = self.role(item["label"])
        return dict(title=self.board["name"], size=[round(value, 3) for value in self.board["size"]],
                    holes=[round(hole["diameter"], 3) for hole in self.board["holes"]],
                    arcs=self.board["arcs"], thickness=round(self.board["thickness"], 3),
                    keys=len(switches(self.board)), meshes=meshes, components=len(self.models),
                    parts=self.parts, mode=self.mode, depth=self.depth, params=self.params, report=self.report)


def transact(previous, request, cancel, emit):
    from copy import copy
    action = request["action"]
    path = Path(request.get("path", "."))
    if action == "curveOpen":
        project = Project(cancel)
        project.load(path)
    else:
        ensure(previous, "请先打开工程")
        project = copy(previous)
        project.assets = previous.assets.copy()
        project.parts = {key: info.copy() for key, info in previous.parts.items()}
        project.shapes = getattr(previous, "shapes", {}).copy()
        project.cancel = cancel
        if action == "curveDevices":
            project.electronics(path.read_bytes())
        elif action == "curveParts":
            project.import_parts([Path(item) for item in request["paths"]])
        elif action == "curveReplace":
            project.import_parts([path], request["key"])
        elif action == "curveMode":
            project.activate(request["mode"], request.get("params"))
        elif action == "curveEdit":
            project.edit(request["key"], request["role"], request["xyz"])
        elif action == "curveVerify":
            emit("curveReport", report=project.verify())
            return project
        elif action in ("curveSave", "curveExport"):
            (project.save if action == "curveSave" else project.export)(path)
            emit("curveSaved", name=path.name)
            return project
        else:
            raise ValueError("未知操作")
    emit("curveState", **project.preview())
    return project
