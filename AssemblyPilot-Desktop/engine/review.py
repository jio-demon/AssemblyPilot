from html import escape
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
import os
import tempfile


def steps(data, result):
    actions = {"S": "从 +Y 滑入带屏支架" if data["screenFirst"] else "从 +Y 滑入空支架",
               "P": "从 +X 插入主板与隔套", "T": "从上方锁紧 H3 并退刀"}
    return [actions[key] for key in result.get("recommended", "")] + [
        item["action"] for item in result.get("tail", {}).get("steps", [])]


def problems(result, include_alternatives=False):
    items = list(result.get("issues", []))
    if include_alternatives or result["status"] == "infeasible_within_declared_scope":
        for move in result.get("trials", {}).values():
            for step in move["steps"]:
                for hit in step["hits"]:
                    if hit["moving"] == "支架" and hit["obstacle"].startswith("PCB_"):
                        items.append("先装主板会挡住支架滑入，支架须先装")
                    else:
                        items.append(f'{hit["moving"]} 与 {hit["obstacle"]} · {hit["phase"]}干涉')
    return list(dict.fromkeys(items))


def summary(data, result, origin, date):
    return dict(case=data["case"], revision=data["revision"], date=date, key=data["key"],
                snapshot=data["snapshot"], origin=origin, status=result["status"],
                problems=problems(result), findings=problems(result, True), steps=steps(data, result),
                tool=data["tool"], bore=data.get("bore"), clearance=data.get("clearance"),
                legal=result.get("legal", []), notes=data["notes"])


def differences(previous, current):
    if not previous:
        return {}
    before = set(previous.get("findings", previous["problems"]))
    after = set(current["findings"])
    uncertain = current["status"] in ("review", "missing") or previous["status"] in ("review", "missing")
    return {"已解决": [] if uncertain else sorted(before-after), "新增": sorted(after-before),
            "仍存在": sorted(before & after), "待核实": sorted(before-after) if uncertain else []}


def export(path, data, result, current, previous, check):
    output = Path(path)
    if output.suffix.lower() != ".zip":
        raise ValueError("请选择 ZIP 文件")
    def listing(values):
        return "<ol>"+"".join("<li>"+escape(str(item))+"</li>" for item in values)+"</ol>" if values else "<p>暂无记录</p>"
    title = escape(f'{data["name"]} · {data["revision"]} · {data["case"] or "板卡"}')
    changes = differences(previous, current)
    notes = data["notes"] + ["简化包络与名义尺寸须实测核对。", "尚未验证实物装配、公差、供电与 Home Assistant 联调。"]
    engineering = ""
    if "design" in data:
        plan = data["design"]
        notes.extend(plan["warnings"] + plan["hardware"]["warnings"])
        dimensions = " × ".join(map(str,plan["inner"]))
        engineering = f"<h2>主板内腔估算</h2><p>{dimensions} mm，仅计已知顶层器件。独立核对屏幕和线束空间。</p>"
        engineering += listing(plan["advice"])+listing([f'{item["name"]}　{item["spec"]} mm　× {item["qty"]}'
                                                        for item in plan["hardware"]["items"]])
        engineering += "<h2>制造资料复核</h2>"+listing([group["title"]+"　"+("、".join(group["issues"]) or
                        ("已验证" if group["approved"] else "待人工验证")) for group in data["packages"].values()])
    if current["status"] == "infeasible_within_declared_scope":
        notes.append("检查支架避让、工具外径及插入方向，修改后重新验证。")
    comparison = (f'<p>对照 {escape(previous["case"])} · {escape(previous["date"])}</p>' if previous else "<p>首次记录</p>")
    comparison += "".join("<h3>"+key+"</h3>"+listing(values) for key, values in changes.items() if values)
    state = {"reorder":"调整顺序后可装配", "feasible":"指定顺序可行", "infeasible_within_declared_scope":"指定动作内无可行顺序"}.get(current["status"], "资料待复核")
    clearance = ""
    if current["bore"] is not None:
        clearance = f'<p>H3 同轴孔 Ø{current["bore"]} mm · 单侧名义余量 {current["clearance"]} mm</p>'
    html = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <title>仅供评审 · {title}</title><style>body{{max-width:850px;margin:5% auto;padding:0 24px;font:16px/1.8 'Microsoft YaHei',sans-serif;color:#19304b}}
    b{{color:#a94319}}h2{{border-top:1px solid #cdd8e4;padding-top:16px}}</style>
    <b>AssemblyPilot　/　仅供评审 · 未放行制造</b><h1>{title}</h1>
    <p>{escape(current["date"])} · {escape(current["origin"])} · {state}</p>
    <p>输入摘要 {current["snapshot"][:16]}　批杆外径 {escape(str(data["tool"] or "未知"))} mm</p>
    {clearance}<h2>装配问题</h2>{listing(current["problems"])}<h2>建议工序</h2>{listing(current["steps"])}
    {engineering}<h2>改版对比</h2>{comparison}<h2>待确认事项</h2>{listing(notes)}
    <p>仅适用于指定的刚体、方向与工具。详细干涉位置见复验记录的 trials 和 bounds_xy，单位为毫米。</p></html>"""
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as temp:
        staging = Path(temp.name)
    try:
        with ZipFile(staging, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("仅供评审.html", html)
            index = {role:dict(name=Path(name).name, sha256=data["hashes"][role]) for role,name in data["paths"].items()}
            if data["bomFile"]:
                index["bom"] = dict(name=data["bomFile"], sha256=data["bomHash"])
            index["native"] = dict(name="eda.step", sha256=data["hashes"]["native"])
            for name, value in [("文件索引", dict(project=data["board"]["source"], files=index, snapshot=data["snapshot"])),
                                ("复验记录", dict(current=current, result=result, models=data["models"],
                                                heights=data["options"].get("heights", {}))),
                                ("版本差异", changes), ("待确认清单", notes)]:
                archive.writestr(name+".json", json.dumps(value, ensure_ascii=False, indent=2))
        check()
        if output.exists():
            raise ValueError("此文件已存在，请使用新的评审包文件名")
        os.rename(staging, output)
    finally:
        staging.unlink(missing_ok=True)
