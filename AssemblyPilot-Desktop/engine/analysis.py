import base64
import csv
import hashlib
import json
import math
import re
from pathlib import Path

from eda import digest, read_design, source_files


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def signature(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def fingerprint(path):
    return digest(path) if path.is_file() else "missing"


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding="utf8")
    temp.replace(path)


def find_project(path):
    if path.is_dir():
        choices = [item for pattern in ("*.eprj3", "stage0/*/*.eprj3", "*/*.eprj3")
                   for item in path.glob(pattern)]
        if len(choices) != 1:
            raise ValueError("请选择含单个 EDA 工程的目录，或直接打开 .eprj3 文件")
        path = choices[0]
    if path.suffix.lower() != ".eprj3" or not path.is_file():
        raise ValueError("工程文件不存在，请重新关联 .eprj3")
    return path.resolve()


def location(project):
    stage = project.parent.parent
    return stage.parent if stage.name == "stage0" else project.parent


def scenarios(project):
    result = {}
    for file in sorted((location(project)/"stage0/cases").glob("*.json")):
        if file.stem == "index":
            continue
        try:
            spec = read(file)
            if (file.parent/spec["project"]).resolve() == project and spec.get("case") == file.stem:
                result[file.stem] = file
        except (ValueError, KeyError, OSError, TypeError):
            continue
    return result


def material_records(path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            records = parse_table(list(csv.reader(stream)))
    elif path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook
        workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            for sheet in workbook.worksheets:
                records = parse_table(list(sheet.iter_rows(max_col=40, max_row=10001, values_only=True)))
                if records:
                    break
        finally:
            workbook.close()
    else:
        raise ValueError("请选择 CSV 或 XLSX 物料表")
    if not records:
        raise ValueError("未找到含位号、型号或物料编码的明细表")
    return records


def parse_table(rows):
    for index, row in enumerate(rows[:20]):
        columns = [str(cell or "").strip().lower() for cell in row]
        def column(pattern):
            return next((pos for pos, value in enumerate(columns) if re.search(pattern, value)), None)
        ref = column("^(器件)?位号$|^designators?$|^ref$")
        code = column("编码$|料号$|商品编号$|^sku$|lcsc|立创编号")
        model = column("型号$|^规格$|^model$|^part$|^value$")
        quantity = column("单套用量|每机|^qty$|^quantity$|^数量$")
        remark = column("备注|note|comment")
        if ref is None or (model is None and code is None):
            continue
        def text(record, pos):
            return str(record[pos] or "").strip() if pos is not None and pos < len(record) else ""
        items = []
        for row in rows[index+1:]:
            name = text(row, ref)
            if not name or name == text(row, code) == text(row, model):
                continue
            refs = []
            for token in re.split(r"[,，、;\s]+", name):
                span = re.fullmatch(r"([A-Za-z]+)(\d+)[–~-]\1?(\d+)", token)
                if span and 0 <= int(span[3])-int(span[2]) < 500:
                    refs.extend(span[1]+str(num) for num in range(int(span[2]),int(span[3])+1))
                elif token:
                    refs.append(token)
            items.append(dict(ref=name, refs=refs, sku=text(row,code), model=text(row,model), qty=text(row,quantity), note=text(row,remark)))
        return items
    return []


ROLES = ("base", "pcba", "sleeves", "bolts", "tft", "carrier", "cover", "controls", "tool")
ENGINE = signature([digest(Path(__file__).with_name(name+".py"))
                    for name in ("analysis", "planner02", "planner03", "intake", "eda", "sweep")])


class Inputs:
    def __init__(self, project, config, store):
        self.project = project
        self.root = location(project)
        self.reports = self.root/"reports"
        self.cases = scenarios(project)
        self.case = config.get("case", "")
        if self.case and self.case not in self.cases:
            raise ValueError("当前方案已移除或损坏，请重新选择工程与方案")
        self.file = self.cases.get(self.case)
        self.spec = read(self.file) if self.file else {}
        self.revision = self.spec.get("revision", project.stem)
        self.files = {}
        for role, relative in self.spec.get("files", {}).items():
            file = (self.file.parent/relative).resolve()
            if role not in ROLES or not file.is_relative_to(self.root) or file.suffix.lower() not in (".step", ".stp"):
                raise ValueError("装配文件必须是工程目录内的 STEP，外部零件请手动关联")
            self.files[role] = file
        self.options = config.get("overrides", {}).get(self.case, {})
        if not self.spec:
            candidates = [file for file in self.root.glob("*") if file.suffix.lower() in (".step",".stp")
                          and file.stem.lower() in (project.stem.lower(),project.stem.lower()+"-pcba")]
            if len(candidates) == 1:
                self.files["pcba"] = candidates[0]
        for role, value in self.options.get("files", {}).items():
            self.files[role] = Path(value)
        self.sources = source_files(project)
        self.tool = self.options.get("diameter")
        self.axes = self.spec.get("mounting", {}).get("axes", {})
        self.capture = self.reports
        self.local_capture = store/"captures"/signature([str(project), self.sources])
        if (self.local_capture/"capture.json").exists():
            self.capture = self.local_capture
        self.hashes = {key: fingerprint(path) for key, path in self.files.items()}
        self.hashes["native"] = fingerprint(self.capture/"eda.step")
        self.height_key = signature([self.sources,self.hashes.get("pcba")])
        self.manual = {ref:entry for ref,entry in self.options.get("heights", {}).items()
                       if entry.get("binding") == self.height_key}
        self.case_hash = digest(self.file) if self.file else None
        self.deps = dict(engine=ENGINE, project=self.sources, case=self.case_hash, revision=self.revision,
                         geometry=self.hashes, capture=fingerprint(self.capture/"capture.json"),
                         manual=self.manual, tool=self.tool)
        self.key = signature(self.deps)
        candidates = sorted((self.root/"BOM").glob("*.csv")) or sorted((self.root/"BOM").glob("*.xlsx"))
        if not candidates and not self.spec:
            candidates = [file for file in self.root.glob("*") if file.suffix.lower() in (".csv",".xlsx")
                          and ("bom" in file.stem.lower() or "物料" in file.stem)]
        self.bom = Path(config["bom"]) if config.get("bom") else candidates[0] if len(candidates) == 1 else None
        self.report = self.reports/(self.case+".json")
        self.catalog = self.root/"Manufacturing/FA/catalog.csv"
        self.catalog_hash = fingerprint(self.catalog)
        from delivery import sources
        self.delivery = sources(self)
        self.approvals = self.options.get("approvals", {})
        self.all_key = signature([self.key, str(self.bom), fingerprint(self.bom) if self.bom else None,
                                  fingerprint(self.report), fingerprint(self.root/"stage0/pinout.csv"),
                                  {name:fingerprint(path) for name,path in self.cases.items()},
                                  self.options, self.delivery, self.catalog_hash, (project.parent/"sch").is_dir()])

    def bore(self):
        if not self.axes.get("H3") or self.hashes.get("carrier", "missing") == "missing":
            return {}
        from intake import load_step, GeomType
        shape = load_step(self.files["carrier"], self.hashes["carrier"])
        circles = [(edge.radius, edge.arc_center.Z) for edge in shape.edges()
                   if edge.geom_type == GeomType.CIRCLE
                   and math.dist(list(edge.arc_center)[:2], self.axes["H3"]) < .005
                   and abs(edge.length-2*math.pi*edge.radius) < .005]
        if not circles:
            return {}
        radius = min(item[0] for item in circles)
        heights = [height for size,height in circles if abs(size-radius)<.005]
        if len(heights)<2:
            return {}
        diameter = self.tool or self.spec["mounting"]["tool_d"]
        return dict(bore=round(radius*2, 3), clearance=round(radius-diameter/2, 3),
                    anchorZ=round(max(heights),3))

    def data(self):
        board = read_design(self.project)
        notes = []
        parts = {}
        pinout = self.root/"stage0/pinout.csv"
        if pinout.exists():
            with pinout.open(encoding="utf-8-sig") as stream:
                for row in csv.DictReader(stream):
                    if row.get("Ref"):
                        parts[row["Ref"]] = row.get("Part", "")
        bom = []
        if self.bom:
            try:
                bom = material_records(self.bom)
            except Exception as error:
                notes.append("物料表需复核 · "+str(error))
        if bom:
            unmatched = set(board["components"])-{ref for row in bom for ref in row["refs"]}
            if unmatched:
                notes.append("BOM 未匹配位号 · "+", ".join(sorted(unmatched)))
        if not (self.project.parent/"sch").is_dir():
            notes.append("未找到同级 sch 原理图目录")
        if not self.spec:
            notes.append("尚未关联装配方案，可进入 AI 工作台生成评审模型")
        if len(self.manual) != len(self.options.get("heights", {})):
            notes.append("工程或主板模型已变化，原有高度记录需重新确认")
        for role, value in self.hashes.items():
            if role != "native" and value == "missing":
                notes.append("缺少模型 · "+self.files[role].name)
        capture = read(self.capture/"capture.json") if (self.capture/"capture.json").is_file() else {}
        match = bool(capture and capture.get("source") == self.sources and capture.get("uuid") == board["uuid"]
                     and capture.get("step_hash") == self.hashes["native"])
        if not match:
            notes.append("缺少与工程匹配的 EDA 回读，请更新回读资料")
        elif not capture.get("drc"):
            notes.append("PCB 设计规则检查未通过")
        return dict(project=str(self.project), name=self.project.stem, revision=self.revision,
                    case=self.case, cases=list(self.cases), board=board, parts=parts, bom=bom,
                    bomFile=self.bom.name if self.bom else "", bomHash=fingerprint(self.bom) if self.bom else "",
                    axes=self.axes,
                    models=self.spec.get("models", {}), options={**self.options,"heights":self.manual},
                    notes=notes, snapshot=self.all_key,
                    capture=match, drc=capture.get("drc") if match else None, key=self.key,
                    paths={role:str(path) for role,path in self.files.items()}, hashes=self.hashes,
                    roles=ROLES, tool=self.tool or self.spec.get("mounting", {}).get("tool_d"),
                    screenFirst="tft" in self.spec.get("actions", {}).get("S", {}).get("group", []))

    def existing(self):
        if not self.spec or self.manual or self.tool or self.capture != self.reports or not self.report.is_file():
            return None
        report = read(self.report)
        if (report.get("revision") == self.revision and report.get("case") == self.case
                and report.get("case_sha") == self.case_hash and report.get("sha256") == self.hashes
                and report.get("board", {}).get("source") == self.sources):
            return report

    def solve(self):
        import copy
        config = copy.deepcopy(self.spec)
        config["files"] = {role:str(path) for role,path in self.files.items()}
        for ref, entry in self.manual.items():
            config["models"][ref] = dict(height_mm=entry["height"], source=entry["source"])
        return calculate(self.file, self.capture, config, self.tool)


def calculate(file, capture, config=None, diameter=None):
    from intake import inspect
    config = config or read(file)
    info = dict(case=file.stem, revision=config["revision"], case_sha=digest(file),
                stage=1, status="review", issues=[], release=False)
    if config["revision"] == "R0.2":
        import planner02 as planner
    elif config["revision"] == "R0.3":
        import planner03 as planner
    else:
        raise ValueError("此工程尚无匹配的工序规则")
    try:
        geometry = inspect(config, file.parent, capture, info)
        if not info["issues"]:
            if diameter:
                from build123d import Cylinder, Pos
                mount = config["mounting"]
                left, back = mount["axes"]["H3"]
                height = mount["reach"]
                top = geometry["tool"].bounding_box().max.Z
                shoulder = 9.5+height
                rod = Pos(left, back, 9.5+height/2)*Cylinder(diameter/2, height)
                holder = Pos(left, back, (shoulder+top)/2)*Cylinder(mount["holder_d"]/2, top-shoulder)
                geometry["tool"] = rod + holder
                mount.update(tool_d=diameter, source="用户输入的批杆外径，夹头沿用工程值")
            panel = planner.Panel(config, geometry, info)
            planner.solve(panel, info)
    except (ValueError, OSError, KeyError, TypeError, RuntimeError) as error:
        info["issues"].append(str(error)[:350])
        info["status"] = "review"
    return info


def mesh(path, sha, store, loaded=None, check_cancel=lambda: None):
    cache = store/"meshes"/(sha+"-2.json")
    if cache.is_file():
        return read(cache)
    from intake import load_step
    shape = loaded if loaded is not None else load_step(path, sha)
    result = mesh_parts(((part.label or path.stem, part) for part in shape.children or [shape]), check_cancel)
    if digest(path) != sha:
        raise ValueError("模型正在保存")
    save(cache, result)
    return result


def mesh_parts(items, check_cancel, max_triangles=None):
    import numpy as np
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    result = []
    count = 0
    def encode(array, dtype):
        return base64.b64encode(np.asarray(array, dtype=dtype).tobytes()).decode("ascii")
    for label, part in items:
        check_cancel()
        mesher = BRepMesh_IncrementalMesh(part.wrapped, .035, False, .24, False)
        if not mesher.IsDone():
            raise ValueError("零件网格化失败 · "+label)
        points, faces = [], []
        explorer = TopExp_Explorer(part.wrapped, TopAbs_FACE)
        while explorer.More():
            face = TopoDS.Face(explorer.Current())
            location = TopLoc_Location()
            triangles = BRep_Tool.Triangulation_s(face, location)
            if triangles is None:
                raise ValueError("零件表面缺少三角网格 · "+label)
            count += triangles.NbTriangles()
            if max_triangles and count>max_triangles:
                raise ValueError("机械件预览超过 50 万三角面，请简化模型或分批试装")
            if max_triangles:
                check_cancel()
            transform = location.Transformation()
            offset = len(points)-1
            points.extend(triangles.Node(index).Transformed(transform).Coord() for index in range(1, triangles.NbNodes()+1))
            reverse = face.Orientation()==TopAbs_REVERSED
            for triangle in triangles.Triangles():
                first, second, third = triangle.Get()
                if reverse:
                    second, third = third, second
                faces.append((offset+first,offset+second,offset+third))
            explorer.Next()
        if not points or not faces:
            raise ValueError("STEP 没有可见的三角面")
        result.append(dict(label=label,
                           positions=encode(points, "<f4"),
                           triangles=encode(faces, "<u4")))
    return result


def positive(value):
    number = float(value)
    if not math.isfinite(number) or not 0 < number <= 1000:
        raise ValueError("请输入大于 0 且不超过 1000 mm 的数值")
    return number
