from functools import lru_cache

from pilot_cad import TITLES


def nearby(labels, bounds):
    active = []
    for label in sorted(labels, key=lambda name: bounds[name].min.X):
        box = bounds[label]
        active = [other for other in active if bounds[other].max.X > box.min.X]
        for other in active:
            candidate = bounds[other]
            if candidate.max.Y > box.min.Y and box.max.Y > candidate.min.Y:
                yield other, label
        active.append(label)


def verify(groups, tools, order, driver, check=lambda: None, board_cache=None, evidence=None, fit=None, trial=None,pose_keys=None,travel=None):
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
    bounds = dict(board_cache["bounds"]) if board_cache is not None else {}
    bounds.update({label:entity.bounding_box() for label, entity in nodes.items() if label not in bounds})
    lift = max(box.max.Z for box in bounds.values())-min(box.min.Z for box in bounds.values())+10

    @lru_cache(maxsize=None)
    def slabs(label):
        return piece(label, nodes[label])

    def record(state, moving, fixed, phase, detail):
        issues.append(dict(state=state, moving=moving, fixed=fixed, phase=phase, detail=detail))

    pairs = board_cache.setdefault("trial_pairs",{}) if board_cache is not None and pose_keys else None

    def test(moving, fixed, phase, rise=0, vector=None):
        check()
        if pairs is None:
            return intersect(moving,fixed,phase,rise,vector)
        key = (moving,fixed,pose_keys.get(moving),pose_keys.get(fixed),phase,vector)
        if key in pairs:
            issues.extend(pairs[key])
            return
        start = len(issues)
        intersect(moving,fixed,phase,rise,vector)
        if len(pairs)>=16000:
            pairs.clear()
        if not any(issue["state"]=="review" for issue in issues[start:]):
            pairs[key] = issues[start:]

    def intersect(moving, fixed, phase, rise, vector):
        first, second = bounds[moving], bounds[fixed]
        if fit and "Base" in (moving,fixed):
            box, delta = (second,-rise) if moving=="Base" else (first,rise)
            left, front, right, back = fit["cavity"]
            if (box.min.Z+min(0,delta) >= 0 and box.min.X > left+1e-5 and box.max.X < right-1e-5
                    and box.min.Y > front+1e-5 and box.max.Y < back-1e-5):
                return
        motion = vector or (0,0,rise)
        overlap = [min(end+max(0, delta), other_end)-max(start+min(0, delta), other_start)
                   for start, end, other_start, other_end, delta in
                   zip(first.min, first.max, second.min, second.max, motion)]
        if min(overlap) <= 1e-6:
            return
        try:
            if any(motion):
                if first.min.Z >= second.max.Z-1e-6 and motion[2] > 0:
                    return
                try:
                    collision = path(slabs(moving), slabs(fixed), motion, True)
                except ValueError:
                    for box, obstacle, sign in ((first, fixed, 1), (second, moving, -1)):
                        center = [coord+sign*delta/2 for coord,delta in zip(box.center(),motion)]
                        envelope = Pos(*center)*Box(*(size+abs(delta) for size,delta in zip(box.size,motion)))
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
                solids = Compound(common.Shape()).solids()
                volume = sum(solid.volume for solid in solids)
                if volume > 1e-6:
                    boxes = [solid.bounding_box() for solid in solids]
                    thickness = max(min(box.size) for box in boxes)
                    center = list(boxes[0].center())
                    hint = " · 极薄相交，请核对接触面" if thickness < .001 else ""
                    record("blocked", moving, fixed, phase, f"相交 {volume:.4g} mm³ · 最小轴向尺寸 {thickness:.4g} mm{hint}")
                    issues[-1].update(volume=volume, thickness=thickness, center=center)
        except Exception as error:
            record("review", moving, fixed, phase, "未检查 · "+str(error)[:100])

    cached = board_cache is not None and "static" in board_cache
    if cached:
        issues.extend(dict(issue) for issue in board_cache["static"])
    for moving, fixed in nearby(roles, bounds):
        if cached and roles[moving] == roles[fixed] == "board":
            continue
        test(moving, fixed, "最终位置")
    if board_cache is not None and not cached:
        board_cache["static"] = [dict(issue) for issue in issues
                                 if roles[issue["moving"]] == roles[issue["fixed"]] == "board"]
    alternatives = []
    if trial is not None:
        installed = []
        distances = [max(list(box.max)[axis] for box in bounds.values())-
                     min(list(box.min)[axis] for box in bounds.values())+10 for axis in range(3)]
        for step in trial:
            labels = list(groups["board"]) if step["id"]=="board" else [step["id"]]
            best = None
            for direction in step["directions"]:
                vector = tuple((1 if direction[0]=="+" else -1)*value if name==direction[1] else 0
                               for name,value in zip("XYZ",distances))
                start = len(issues)
                for moving in labels:
                    for fixed in installed:
                        test(moving,fixed,"装入路径 "+direction,vector=vector)
                        if len(issues)>start:
                            break
                    if len(issues)>start:
                        break
                found = issues[start:]
                del issues[start:]
                if not found:
                    best = ([],vector,direction)
                    break
                alternatives.extend(found)
                if best is None or found[0]["state"]=="review":
                    best = (found,vector,direction)
            failed,vector,direction = best
            issues.extend(failed)
            title = step["title"]+" · 从 "+direction+" 装入"
            steps.append(title)
            motions.append(dict(id=step["id"],title=title,duration=1200,offset=list(vector)))
            installed.extend(labels)
            tool = "Driver"+step["id"][5:]
            if step["id"].startswith("Screw") and tool in tools:
                for fixed in installed:
                    test(tool,fixed,"批杆通道")
                    test(tool,fixed,"批杆进退",lift)
        if len(installed)!=len(roles) or set(installed)!=set(roles):
            raise ValueError("试装顺序未完整覆盖所有零件")
    for label,distance in (travel or {}).items():
        for fixed in roles:
            if fixed not in (label,label[4:]):
                test(label,fixed,"按键试压", -distance)
    for label in (groups.get("lid", {}) if trial is None else []):
        if label != "Cover":
            start = len(issues)
            test(label, "Cover", "合盖后外装", lift)
            alternatives.extend(issues[start:])
            del issues[start:]
            test(label, "Cover", "盖内预装", -lift)
    installed = list(groups.get("base", {}))
    for role in ([] if trial is not None else ["nuts", *order]):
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
    if fit:
        for ref in fit.get("missing",[]):
            record("blocked",ref,"Cover","控件缺失","空间或杆径不足，未生成控件")
    if evidence:
        for issue in issues:
            issue["sources"] = {ref:evidence[ref]["source"] for ref in (issue["moving"], issue["fixed"]) if ref in evidence}
    return dict(issues=issues, steps=steps, alternatives=alternatives, demo=motions if trial else [], motions=[] if issues else motions,
                byLabel=roles, blocked=sum(item["state"] == "blocked" for item in issues),
                unchecked=sum(item["state"] != "blocked" for item in issues))


def write_models(folder, groups, check_cancel=lambda: None, progress=lambda text: None):
    from build123d import Compound, export_step, import_step
    from copy import copy
    from analysis import digest

    folder.mkdir(parents=True, exist_ok=False)
    parts, files = [], {}
    for index, (role, items) in enumerate(groups.items(),1):
        check_cancel()
        progress(f"写入分组 STEP · {index}/{len(groups)} · {role} · {len(items)} 件")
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
        if not export_step(Compound(children=group, label=role), filename):
            raise ValueError(f"导出失败 · {role}")
        check_cancel()
        progress(f"回读分组 STEP · {role} · 核对实体数量与位置")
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
        files[filename.name] = sha
    filename = folder/"Assembly.step"
    check_cancel()
    progress("写入整机 STEP · "+str(len(parts))+" 件")
    assembly = Compound(children=parts, label="AssemblyPilot")
    if not export_step(assembly, filename):
        raise ValueError("整机 STEP 导出失败")
    check_cancel()
    progress("回读整机 STEP · 核对实体与轮廓尺寸")
    check = import_step(filename)
    if not check.is_valid or len(check.solids()) != len(assembly.solids()):
        raise ValueError("STEP 重读实体校验失败")
    for original, actual in zip(assembly.bounding_box().size, check.bounding_box().size):
        if abs(original-actual) > .01:
            raise ValueError("STEP 尺寸重读偏差超过 0.01 mm")
    files[filename.name] = digest(filename)
    return files
