import csv
import hashlib
import io
import json
import math
import os
import re
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, BadZipFile

from analysis import fingerprint, material_records, signature
from assist import CATALOG_COLUMNS, write_reference


CHANNELS = {
    "PCB": ("PCB", "核对板厚、层叠、外形、钻孔和铜层，完成板厂可制造性检查。"),
    "SMT": ("SMT", "核对贴装位号、坐标原点、板面、旋转角、极性及不贴清单。"),
    "LCSC": ("立创商城", "单套用量。核对 C 编码、封装、模块与裸片、接口线序及配套线束，复核替代料。"),
    "FA": ("嘉立创 FA", "核对头型、支撑件内径、绝缘、材料、有效牙深、防松与工具可达性。"),
    "CAD": ("3D 打印 / CNC", "独立零件逐件核对材料、数量、单位、收缩、公差、螺纹与后处理。"),
}
HELD_BOARDS = {"92e89bac6d1eae14":"R0.2", "5e89632db53a7f39":"R0.3"}


def sources(inputs):
    root = inputs.root
    directory = root/"Manufacturing"
    groups = {key:[] for key in CHANNELS}
    for key, patterns in {"PCB":["*.zip"], "SMT":["*.xlsx","*.csv"],
                          "CAD":["*.step","*.stp","*.stl"]}.items():
        for pattern in patterns:
            groups[key].extend(sorted(file for file in (directory/key).glob(pattern)
                                      if file.is_file() and not file.name.startswith("~$")
                                      and file.resolve().is_relative_to(root)))
    if not groups["PCB"]:
        groups["PCB"] = sorted((root/"checks").glob("*CAM*.zip"))
    if inputs.bom:
        groups["LCSC"].append(inputs.bom)
    if not groups["CAD"] and inputs.case:
        groups["CAD"] = [inputs.files[role] for role in ("base","carrier","cover") if role in inputs.files]
        groups["CAD"].extend(root/"stage0/STEP"/name for name in ("08a_key.step","08b_knob.step")
                             if (root/"stage0/STEP"/name).is_file())
    return {key:[dict(name=file.name, path=str(file), sha256=fingerprint(file)) for file in files]
            for key,files in groups.items()}


def check_cam(path, issues):
    with ZipFile(path) as archive:
        entries = archive.infolist()
        unsafe = any(re.search(r"(^[/\\]|:|(^|[/\\])\.\.([/\\]|$))", item.filename) for item in entries)
        if unsafe or sum(item.file_size for item in entries) > 256*1024**2:
            issues.append("CAM 含异常路径或展开超过 256 MB")
            return
        extensions = {Path(item.filename).suffix.upper() for item in entries if item.file_size}
        if not {".GTL",".GBL",".GKO",".DRL"} <= extensions:
            issues.append("缺少铜层、外形或钻孔文件（GTL / GBL / GKO / DRL）")
        if archive.testzip():
            issues.append("CAM 压缩包校验失败")


def check_smt(files, board, issues):
    tables = [Path(item["path"]) for item in files if re.search("bom|物料", item["name"], re.I)]
    picks = [Path(item["path"]) for item in files if re.search("pick|坐标|placement|cpl", item["name"], re.I)]
    if len(tables) != 1 or len(picks) != 1 or tables[0] == picks[0] or len(files) != 2 or picks[0].suffix.lower() != ".csv":
        issues.append("需要唯一贴片 BOM 和一份贴装坐标 CSV")
        return
    rows = material_records(tables[0])
    refs = [ref for row in rows for ref in row["refs"]]
    placed = []
    with picks[0].open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            fields = {str(key).strip().lower():str(value or "").strip() for key,value in row.items()}
            def column(*names):
                return next((fields[name] for name in names if name in fields), "")
            placed.append(column("designator","ref","位号"))
            if column("layer","side","层","板面").lower() not in ("top","bottom","t","b","顶层","底层"):
                issues.append("贴装板面无效")
                break
            for value in (column("x","mid x","x_mm"), column("y","mid y","y_mm"), column("rotation","angle","角度")):
                if not math.isfinite(float(value.lower().removesuffix("mm"))):
                    raise ValueError("坐标或角度无效")
    if not refs or sorted(refs) != sorted(placed) or len(set(refs)) != len(refs) or set(refs)-set(board["components"]):
        issues.append("贴片 BOM 与坐标位号不一致、重复或超出板卡")


def check_shop(data, issues):
    refs = [ref for row in data["bom"] for ref in row["refs"]]
    if not refs or set(data["board"]["components"])-set(refs) or len(refs) != len(set(refs)):
        issues.append("物料表缺失、位号重复或未覆盖板卡")
    if any(not re.fullmatch(r"C[0-9]+", row["sku"]) or not re.fullmatch(r"[1-9][0-9]*", row["qty"])
           or not row["model"] or len(row["refs"]) != int(row["qty"]) for row in data["bom"]):
        issues.append("需核对 C 编码、型号及单套用量")
    if HELD_BOARDS.get(data["board"]["uuid"]) == "R0.2":
        issues.append("电容 C2 替代规格尚待复核")


def check_cad(files, issues):
    if not files:
        issues.append("缺少独立零件 STEP 或 STL")
    for item in files:
        path = Path(item["path"])
        if re.search(r"proxy|controls|assembly|panelr0|整机|总装|包络", path.stem, re.I):
            issues.append("请拆分零件，排除整机、代理件和组合件")
        with path.open("rb") as stream:
            header = stream.read(128)
            if path.suffix.lower() == ".stl":
                count = int.from_bytes(header[80:84], "little")
                if not (count and path.stat().st_size == 84+50*count):
                    raise ValueError("请使用包含三角面的二进制 STL")
            else:
                stream.seek(max(0,path.stat().st_size-256))
                if b"ISO-10303-21;" not in header or b"END-ISO-10303-21;" not in stream.read():
                    raise ValueError("STEP 不完整")


def packages(inputs, data, result):
    groups = {}
    design = data["design"]
    hardware = design["hardware"]
    for key, (title, instruction) in CHANNELS.items():
        files = inputs.delivery[key]
        issues = []
        if any(item["sha256"] == "missing" for item in files):
            issues.append("资料已断链")
        if any(re.search(r"review|评审|草稿|draft|proxy|仅供参考", item["name"], re.I) for item in files):
            issues.append("发现仅供评审的文件，请换用同版正式文件")
        if len({item["name"].casefold() for item in files}) != len(files):
            issues.append("存在重名文件")
        if key in ("PCB", "SMT") and data["drc"] is not True:
            issues.append("需同版 EDA 回读和 PCB DRC 通过记录")
        if key in ("CAD","FA"):
            if result.get("status") not in ("feasible","reorder"):
                issues.append("装配复验未通过")
            if design["warnings"]:
                issues.append("结构建议中有待核对项")
        try:
            if key == "PCB":
                if len(files) == 1:
                    check_cam(files[0]["path"], issues)
                else:
                    issues.append("需要唯一的 Gerber / 钻孔 ZIP")
            elif key == "SMT":
                check_smt(files, data["board"], issues)
            elif key == "LCSC":
                check_shop(data, issues)
            elif key == "FA":
                issues.extend(hardware["warnings"])
                if not design["config"]["source"] or not all(item["code"] for item in hardware["items"]):
                    issues.append("缺少两项订货号或尺寸依据")
                if inputs.catalog_hash != "missing":
                    matches = data["catalog"]["items"]
                    for index,item in enumerate(hardware["items"]):
                        if item["code"] and not any(candidate["code"] == item["code"] and
                                ((index == 0 and candidate["category"] == "螺钉" and candidate["length"] == design["config"]["length"])
                                 or (index == 1 and candidate["category"] != "螺钉")) for candidate in matches):
                            issues.append(item["name"]+"订货号与选型表不匹配")
            elif key == "CAD":
                check_cad(files, issues)
                if inputs.case and any(Path(item["path"]).parent != inputs.root/"Manufacturing/CAD" for item in files):
                    issues.append("自动发现装配参考件，请在 Manufacturing/CAD 放入完整加工件")
        except (OSError, ValueError, BadZipFile, RuntimeError, csv.Error, KeyError) as error:
            issues.append("文件需复核 · "+str(error)[:125])
        if inputs.spec.get("status") == "reference_only_not_released" or data["board"]["uuid"] in HELD_BOARDS:
            issues.append("工程暂缓制造，保留评审状态")
        dependencies = [key, data["board"]["source"], data["revision"], data["case"], files]
        if key in ("SMT","PCB"):
            dependencies.append(inputs.deps["capture"])
        if key in ("FA","CAD"):
            dependencies.extend([inputs.key, design])
        if key == "FA":
            dependencies.append(inputs.catalog_hash)
        token = signature(dependencies)
        approval = inputs.approvals.get(key, {})
        valid = bool(approval and approval.get("digest") == token and not issues)
        groups[key] = dict(title=title, instruction=instruction, files=files, issues=list(dict.fromkeys(issues)),
                           digest=token, approved=valid, stale=bool(approval and not valid),
                           evidence=approval if valid else None)
    return groups


def table(rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    for row in rows:
        writer.writerow(["'"+cell if isinstance(cell,str) and cell.lstrip().startswith(("=", "+", "-", "@")) else cell
                         for cell in row])
    return stream.getvalue().encode("utf-8-sig")


def write_design(archive, data):
    plan = data["design"]
    rows = [["项目","X / 宽 mm","Y / 深 mm","Z / 高或孔径 mm","依据"],
            ["板卡", *data["board"]["size"], data["board"]["thickness"], "EDA"],
            ["内腔估算", *plan["inner"], "按已知尺寸"],
            ["外形估算", *plan["outer"], "等厚壁假设"]]
    rows.extend([hole["name"], *hole["xy"], hole["diameter"], "EDA 非金属化圆孔"] for hole in plan["holes"])
    rows.extend([ref,*entry["xy"],entry["height"],entry["source"]] for ref,entry in plan["heights"].items())
    if plan["access"]:
        rows.append(["H3 工具孔",*data["axes"]["H3"],plan["access"],"建议值"])
    archive.writestr("结构参考/尺寸.csv", table(rows))
    archive.writestr("结构参考/参数与待确认.json", json.dumps(plan, ensure_ascii=False, indent=2))
    archive.writestr("结构参考/使用说明.txt", "仅供设计评审。单位 mm，XY 沿用板卡，Z=0 为内底面。简化板只含板框与非金属化圆孔。"
                     "内腔为已知顶层器件及板卡的空间估算，未计屏幕、线束、插拔、散热、底层器件与公差。"
                     "轴或按键穿壳时请单独建开口。STEP 包络体不可直接制造。\n"+"\n".join(plan["warnings"]+plan["advice"]))


def write_channel(archive, key, data, formal):
    group = data["packages"][key]
    prefix = key+"/"
    manifest = {**group, "files":[dict(name=item["name"],sha256=item["sha256"]) for item in group["files"]]}
    archive.writestr(prefix+"核对清单.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    if key == "PCB":
        board = data["board"]
        archive.writestr(prefix+"板卡参数.csv", table([["宽 mm","高 mm","厚 mm","非金属化圆孔数","DRC"],
                                                      [*board["size"],board["thickness"],len(board["holes"]),data["drc"]]]))
    if key == "SMT":
        archive.writestr(prefix+"位号核对表-非贴装坐标.csv", table([["位号","器件","层 ID","EDA 角度"]]+[
            [ref,data["parts"].get(ref),part["layer"],part["angle"]] for ref,part in data["board"]["components"].items()]))
    if key == "LCSC":
        archive.writestr(prefix+"单套物料核对表.csv", table([["C编码","型号","单套用量","位号"]]+[
            [row["sku"],row["model"],row["qty"],row["ref"]] for row in data["bom"]]))
    if key == "FA":
        design = data["design"]
        if not formal:
            archive.writestr(prefix+"catalog.csv", table([CATALOG_COLUMNS]))
            archive.writestr(prefix+"匹配候选.csv", table([["类型","订货号","匹配规格","来源"]]+[
                [item["category"],item["code"],item["description"],item["source"]] for item in data["catalog"]["items"]]))
        archive.writestr(prefix+"主板紧固件.csv", table([["名称","规格 mm","数量","订货号","依据"]]+[
            [item["name"],item["spec"],item["qty"],item["code"],design["config"]["source"]]
            for item in design["hardware"]["items"]]))
    if key == "CAD":
        archive.writestr(prefix+"独立件明细.csv", table([["零件文件","SHA256"]]+[
            [item["name"],item["sha256"]] for item in group["files"]]))
    if formal:
        for item in group["files"]:
            content = Path(item["path"]).read_bytes()
            if hashlib.sha256(content).hexdigest() != item["sha256"]:
                raise ValueError("归集时原文件已变化，需复验")
            archive.writestr(prefix+"原文件/"+item["name"], content)


def deliver(path, data, kind, check):
    output = Path(path)
    if output.suffix.lower() != ".zip" or output.exists():
        raise ValueError("请另存为新的 ZIP 文件")
    groups = data["packages"]
    formal = kind not in ("reference","checklist")
    selected = list(groups) if kind in ("all","checklist") else [kind]
    if formal and (any(key not in groups or not groups[key]["approved"] for key in selected)
                   or (kind == "all" and not data["whole"])):
        raise ValueError("当前分项或整机尚未放行")
    title = ("整机制造" if kind == "all" else "分项制造 · "+kind) if formal else "仅供评审"
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as temp:
        staging = Path(temp.name)
    try:
        with ZipFile(staging, "w", compression=ZIP_DEFLATED) as archive:
            lines = [title, data["name"], data["revision"], data["case"], data["snapshot"]]
            if not formal:
                write_design(archive, data)
            if kind == "reference":
                write_reference(archive, data)
            else:
                for key in selected:
                    group = groups[key]
                    lines.extend(["",group["title"],group["instruction"],*group["issues"]])
                    write_channel(archive, key, data, formal)
            archive.writestr(title+".txt", "\n".join(lines))
        check()
        if output.exists():
            raise ValueError("目标已存在，请选择新文件名")
        os.rename(staging, output)
    finally:
        staging.unlink(missing_ok=True)
