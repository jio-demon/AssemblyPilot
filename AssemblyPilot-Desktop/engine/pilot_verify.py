from functools import lru_cache
from itertools import combinations

from pilot_cad import TITLES


def verify(groups, tools, order, driver, check=lambda: None):
    from sweep import piece, path
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from build123d import Box, Compound, Pos

    issues, motions, steps = [], [], []
    nodes = {}
    roles = {}
    for role, items in groups.items():
        for label, entity in items.items():
            if label in nodes or label in tools:
                raise ValueError("装配件名称重复 · "+label)
            nodes[label] = entity
            roles[label] = role
    nodes.update({label:entity for label, (_, entity) in tools.items()})
    bounds = {label:entity.bounding_box() for label, entity in nodes.items()}
    lift = max(box.max.Z for box in bounds.values())-min(box.min.Z for box in bounds.values())+10

    @lru_cache(maxsize=None)
    def slabs(label):
        return piece(label, nodes[label])

    def record(state, moving, fixed, phase, detail):
        issues.append(dict(state=state, moving=moving, fixed=fixed, phase=phase, detail=detail))

    def test(moving, fixed, phase, rise=0):
        check()
        first, second = bounds[moving], bounds[fixed]
        overlap = [min(end+max(0, delta), other_end)-max(start+min(0, delta), other_start)
                   for start, end, other_start, other_end, delta in
                   zip(first.min, first.max, second.min, second.max, (0, 0, rise))]
        if min(overlap) <= 1e-6:
            return
        try:
            if rise:
                if first.min.Z >= second.max.Z-1e-6 and rise > 0:
                    return
                try:
                    collision = path(slabs(moving), slabs(fixed), (0, 0, rise), True)
                except ValueError:
                    for box, obstacle, delta in ((first, fixed, rise), (second, moving, -rise)):
                        envelope = Pos(*box.center())*Pos(0, 0, delta/2)*Box(box.size.X, box.size.Y, box.size.Z+abs(delta))
                        intersection = BRepAlgoAPI_Common(envelope.wrapped, nodes[obstacle].wrapped)
                        if intersection.IsDone() and not Compound(intersection.Shape()).solids():
                            return
                    raise
                if collision:
                    record(collision["state"], moving, fixed, phase,
                           collision.get("reason") or f"{collision['phase']} · 截面 {collision.get('area_mm2', 0)} mm²")
            else:
                common = BRepAlgoAPI_Common(nodes[moving].wrapped, nodes[fixed].wrapped)
                if not common.IsDone():
                    raise ValueError("相交计算失败")
                volume = sum(solid.volume for solid in Compound(common.Shape()).solids())
                if volume > 1e-6:
                    record("blocked", moving, fixed, phase, f"相交 {volume:.4g} mm³")
        except Exception as error:
            record("review", moving, fixed, phase, "未检查 · "+str(error)[:100])

    for moving, fixed in combinations(roles, 2):
        test(moving, fixed, "最终位置")
    alternatives = []
    for label in groups.get("lid", {}):
        if label != "Cover":
            start = len(issues)
            test(label, "Cover", "合盖后外装", lift)
            alternatives.extend(issues[start:])
            del issues[start:]
            test(label, "Cover", "盖内预装", -lift)
    installed = list(groups.get("base", {}))
    for role in ["nuts", *order]:
        if role not in groups or "base" not in groups:
            continue
        rise = -lift if role == "nuts" else lift
        if role == "fasteners" and "board" not in {roles[key] for key in installed}:
            record("blocked", "fasteners", "board", "先后约束", "固定主板前应安放主板")
        for label in groups[role]:
            for fixed in installed:
                test(label, fixed, "装入路径", rise)
            if role == "fasteners":
                installed.append(label)
                motions.append(dict(id=label, offset=[0, 0, rise], title="放置 "+label, duration=850, tool=False))
        title = "从底部放置螺母" if role == "nuts" else TITLES[role]
        if role != "fasteners":
            motions.append(dict(id=role, offset=[0, 0, rise], title=title, duration=1650, tool=False))
            installed.extend(groups[role])
        steps.append(title)
        for name, (stage, _) in tools.items():
            if stage == role:
                for fixed in installed:
                    test(name, fixed, "批杆通道")
                    test(name, fixed, "批杆进退", lift)
                box = bounds[name]
                motions.append(dict(id=name, title=f"锁紧 {name[6:]} 号螺钉并退刀", duration=1200,
                                    tool=True, offset=[0, 0, lift], diameter=driver,
                                    origin=[box.center().X, box.center().Y, box.min.Z]))
    for name, (stage, _) in tools.items():
        if stage == "end":
            for fixed in roles:
                test(name, fixed, "插拔通道")
    return dict(issues=issues, steps=steps, alternatives=alternatives, motions=[] if issues else motions,
                byLabel=roles, blocked=sum(item["state"] == "blocked" for item in issues),
                unchecked=sum(item["state"] != "blocked" for item in issues))


def write_models(folder, groups, reuse=None, check_cancel=lambda: None, preview_store=None):
    from build123d import Compound, export_step, import_step
    from copy import copy
    from analysis import digest, mesh
    import shutil

    folder.mkdir(parents=True, exist_ok=False)
    parts, files = [], {}
    for role, items in groups.items():
        check_cancel()
        group = []
        for label, entity in items.items():
            check_cancel()
            if not entity.is_valid or entity.volume <= 0:
                raise ValueError("无效实体 · "+label)
            node = copy(entity)
            node.label = label
            group.append(node)
            parts.append(copy(node))
        filename = folder/(role+".step")
        if reuse and role in reuse:
            shutil.copyfile(reuse[role],filename)
            files[filename.name] = digest(filename)
            continue
        if not export_step(Compound(children=group, label=role), filename):
            raise ValueError(f"导出失败 · {role}")
        check_cancel()
        sha = digest(filename)
        loaded = import_step(filename)
        restored = list(loaded.children) or [loaded]
        if not loaded.is_valid or len(restored) != len(group):
            raise ValueError("分件 STEP 重读失败 · "+role)
        for entity, actual in zip(group, restored):
            before, after = entity.bounding_box(), actual.bounding_box()
            if len(entity.solids()) != len(actual.solids()) or any(abs(left-right)>.01 for left,right in
                    zip([*before.min,*before.max], [*after.min,*after.max])):
                raise ValueError("分件实体数量或位置不符 · "+entity.label)
        if preview_store is not None:
            mesh(filename, sha, preview_store, loaded, check_cancel)
        files[filename.name] = sha
    filename = folder/"Assembly.step"
    check_cancel()
    assembly = Compound(children=parts, label="AssemblyPilot")
    if not export_step(assembly, filename):
        raise ValueError("整机 STEP 导出失败")
    check_cancel()
    check = import_step(filename)
    if not check.is_valid or len(check.solids()) != len(assembly.solids()):
        raise ValueError("STEP 重读实体校验失败")
    for original, actual in zip(assembly.bounding_box().size, check.bounding_box().size):
        if abs(original-actual) > .01:
            raise ValueError("STEP 尺寸重读偏差超过 0.01 mm")
    files[filename.name] = digest(filename)
    return files
