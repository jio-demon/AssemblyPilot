import contextlib
from copy import deepcopy
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import time
import threading
import queue

if __name__ == "__main__":
    from pilot_limits import Budget
    budget = Budget()
else:
    budget = None

from analysis import Inputs, find_project, location, mesh, positive, read, save, scenarios, signature, ROLES
from review import export, summary, differences
from assist import design, match_catalog, settings, suggestions
from delivery import deliver, packages
from pilot_api import Service
from pilot_skills import SkillStore
from pilot_workspace import Workspace

STORE = Path(os.environ["LOCALAPPDATA"])/"AssemblyPilot-AI-0.6"
SETTINGS = STORE/"projects.json"


def emit(kind, **payload):
    print(json.dumps(dict(kind=kind, **payload), ensure_ascii=True, allow_nan=False), flush=True)


def compute(inputs, data, force, cache):
    if not inputs.spec or not data["capture"] or not data["drc"] or "missing" in inputs.hashes.values():
        return dict(status="missing", release=False, issues=data["notes"]), "资料待补"
    if not force and cache.is_file():
        return read(cache), "复验缓存"
    if not force:
        report = inputs.existing()
        if report:
            return report, "已有报告"
    emit("busy", text="正在计算干涉、装配顺序与工具空间")
    return inputs.solve(), "本次复验"


class Session:
    def __init__(self):
        self.settings = read(SETTINGS) if SETTINGS.is_file() else {}
        self.project = None
        self.inputs = None
        self.ready = False
        self.waiting = None
        self.pending = None
        self.last_stamp = None
        self.last_check = 0
        self.workspace = None
        self.service = Service(STORE)
        self.skills = SkillStore(STORE)
        self.cancel = threading.Event()

    def cancel_check(self):
        if self.cancel.is_set():
            raise ValueError("已停止任务，保留上次完成的版本")
        if budget:
            budget.check(emit)

    def projects(self):
        recent = list(self.settings)
        for base in [Path(__file__).resolve().parents[3], *(location(Path(item)).parent for item in recent[:3])]:
            for rev in ("02", "03"):
                file = base/f"AssemblyPilot-R{rev}"/f"stage0/PanelR{rev}/PanelR{rev}.eprj3"
                if file.is_file() and str(file) not in recent:
                    recent.append(str(file))
        emit("projects", items=[dict(path=path, name=Path(path).stem, exists=Path(path).is_file(),
                                    case=self.settings.get(path, {}).get("case", "")) for path in recent])

    def inspect(self):
        return Inputs(self.project, self.config, STORE)

    def check(self):
        if self.inspect().all_key != self.inputs.all_key:
            self.ready = False
            raise ValueError("输入已更新，等待保存完成后复验")

    def persist(self):
        self.settings = {str(self.project): self.config, **{path:entry for path,entry in self.settings.items()
                         if path != str(self.project)}}
        save(SETTINGS, self.settings)

    def open(self, path, case=None):
        project = find_project(Path(path))
        config = self.settings.get(str(project), {}).copy()
        options = scenarios(project)
        if case is not None and case not in options and case != "":
            raise ValueError("未找到该装配方案")
        if case is not None:
            config["case"] = case
        elif config.get("case") not in options:
            config["case"] = next(iter(options)) if len(options) == 1 else ""
        self.config, self.project = config, project
        self.waiting = self.pending = self.inputs = None
        self.history_path = STORE/"history"/(signature(str(project))+".json")
        self.history = read(self.history_path) if self.history_path.exists() else []
        self.refresh(force=bool(case))

    def refresh(self, force=False):
        self.workspace = None
        self.ready = False
        emit("busy", text="正在核对工程版本与模型")
        inputs = self.inputs = self.inspect()
        data = inputs.data()
        self.persist()
        self.projects()
        cache = STORE/"results"/(inputs.key+".json")
        result, origin = compute(inputs, data, force, cache)
        try:
            data.update(inputs.bore())
        except Exception as error:
            data["notes"].append("支架同轴孔待核对 · "+str(error)[:120])
        for trial in result.get("trials", {}).values():
            for step in trial["steps"]:
                for hit in step["hits"]:
                    if hit["moving"].startswith("H3") and hit.get("z_range"):
                        data.setdefault("anchorZ", hit["z_range"][1])
        data["suggestions"] = suggestions(inputs, data)
        data["bounds"] = {ref:item["step_bounds"] for ref,item in result.get("models", {}).items() if item.get("step_bounds")}
        data["design"] = design(data, result)
        data["catalog"] = match_catalog(inputs.catalog, data["design"])
        data["packages"] = packages(inputs, data, result)
        data["whole"] = result.get("release") is True and all(item["approved"] for item in data["packages"].values())
        self.check()
        if origin == "本次复验":
            save(cache, result)
        if origin == "已有报告":
            date = datetime.fromtimestamp(inputs.report.stat().st_mtime)
        elif origin == "复验缓存":
            date = datetime.fromtimestamp(cache.stat().st_mtime)
        else:
            date = datetime.now()
        current = summary(data, result, origin, date.strftime("%Y-%m-%d %H:%M:%S"))
        if not self.history or self.history[0]["snapshot"] != inputs.all_key or force:
            self.history.insert(0, current)
            self.history = self.history[:80]
            save(self.history_path, self.history)
        self.current, self.result, self.data = current, result, data
        emit("state", data=data, result=result, current=current, history=self.history,
             diff=differences(self.history[1] if len(self.history)>1 else None, current))
        for role, file in inputs.files.items():
            if inputs.hashes[role] == "missing":
                continue
            try:
                emit("mesh", role=role, parts=mesh(file, inputs.hashes[role], STORE))
            except Exception as error:
                emit("warning", text=f"{file.name} 预览失败 · {str(error)[:150]}")
        self.check()
        self.ready = True
        self.pending = None
        self.last_stamp = None
        emit("ready",snapshot=inputs.all_key)

    def capture(self, executable):
        from eda import capture
        if not executable.is_file() or executable.name.lower() != "lceda-pro.exe":
            raise ValueError("请选择嘉立创 EDA 专业版的 lceda-pro.exe")
        self.waiting = None
        emit("busy", text="正在读取 EDA 工程副本")
        inputs = self.inspect()
        try:
            with contextlib.redirect_stdout(sys.stderr):
                capture(self.project, inputs.local_capture, executable)
        except RuntimeError as error:
            if "已有 EDA 会话" not in str(error):
                raise
            self.waiting = (executable, time.monotonic()+15)
            emit("waiting", text="等待 EDA 空闲 · 仍可查看离线数据")
            return
        self.refresh(True)

    def poll(self):
        if not self.inputs:
            return
        if self.waiting and time.monotonic() >= self.waiting[1]:
            self.capture(self.waiting[0])
            return
        try:
            files = [self.inputs.bom, self.inputs.report, *self.inputs.files.values(),
                     self.inputs.capture/"eda.step", self.inputs.capture/"capture.json",
                     self.inputs.root/"stage0/pinout.csv"]
            files.extend(self.project.parent.rglob("*"))
            files.extend((self.inputs.root/"stage0/cases").glob("*.json"))
            files.extend((self.inputs.root/"BOM").glob("*.csv"))
            files.extend((self.inputs.root/"Manufacturing").glob("*/*"))
            files.extend((self.inputs.root/"checks").glob("*CAM*.zip"))
            files.extend((self.inputs.root/"stage0/STEP").glob("08*.step"))
            stamp = [(file, stat.st_mtime_ns, stat.st_size) for file in files if file and file.exists()
                     for stat in [file.stat()]]
            if not self.pending and self.last_stamp == stamp and time.monotonic()-self.last_check < 30:
                return
            key = self.inspect().all_key
            self.last_stamp = stamp
            self.last_check = time.monotonic()
        except (OSError, ValueError, KeyError) as error:
            self.ready = False
            self.pending = "unreadable"
            raise ValueError("工程读取中断，等待文件恢复 · "+str(error)) from error
        if key != self.inputs.all_key:
            if self.pending == key:
                self.refresh()
            else:
                self.ready = False
                self.pending = key
                emit("busy", text="输入已变更 · 等待文件写入完成")
        elif self.pending:
            self.refresh()

    def handle(self, request):
        action = request["action"]
        if action.startswith("curve"):
            try:
                if budget:
                    budget.check(emit, True)
                from contour_project import transact
                self.curve = transact(getattr(self, "curve", None), request, self.cancel_check, emit)
            except Exception as error:
                emit("curveError", text=str(error)[:300] or "计算失败")
            finally:
                emit("curveDone")
            return
        if action.startswith("ai"):
            try:
                if action=="aiConfig":
                    self.service.configure(request)
                    emit("aiInfo",text="配置已清除" if request.get("clear") else "设置已保存，可测试连接")
                elif action=="aiTest":
                    test = Service(STORE)
                    if "address" in request:
                        test.config = self.service.settings(request)
                    reply, mode = test.ask('仅返回 JSON 对象 {"summary":"OK"}',"JSON connection test",self.cancel_check)
                    if not reply.get("summary"):
                        raise ValueError("模型未返回测试结果")
                    emit("aiInfo",text=f"连接成功 · {mode} · 工程资料使用文本摘要")
                elif action=="aiSkillImport":
                    self.skills.import_folder(Path(request["path"]))
                elif action=="aiSkillUpdate":
                    self.skills.update(request["id"],request["enabled"],request["body"])
                elif action=="aiSkillReset":
                    self.skills.reset(request["id"])
                elif action=="aiStart":
                    if not self.ready or request["snapshot"]!=self.inputs.all_key:
                        raise ValueError("请等待工程完成读取")
                    self.check()
                    if not self.workspace:
                        self.workspace = Workspace(self,STORE,emit)
                    self.workspace.last_shown = None
                    self.workspace.show()
                elif action!="aiSettings":
                    if not self.workspace:
                        raise ValueError("请重新进入 AI 工作台")
                    self.workspace.handle(request)
                if action in ("aiSettings","aiStart","aiConfig") or action.startswith("aiSkill"):
                    emit("aiSettings", config=self.service.public(), skills=self.skills.list())
            except Exception as error:
                if self.workspace and action in ("aiRun","aiManual","aiReplace","aiFit","aiTrial","aiImportParts","aiParts","aiIdentify") and self.ready:
                    self.workspace.show()
                emit("aiError",text=str(error)[:350] or "任务失败")
            finally:
                emit("aiDone")
            return
        if action == "home":
            self.curve = None
            self.project = self.inputs = self.waiting = self.workspace = None
            self.projects()
            return
        if action == "open":
            self.ready = False
            self.open(request["path"], request.get("case"))
            return
        if not self.project:
            raise ValueError("请先打开工程")
        if action in ("design", "approve", "export"):
            self.check()
            if not self.ready or request["snapshot"] != self.inputs.all_key:
                raise ValueError("当前版本待复验")
        if action == "case":
            self.open(self.project, request["case"])
        elif action == "capture":
            self.capture(Path(request["path"]))
        elif action == "export":
            selected = request.get("compare", 1)
            previous = self.history[selected] if 0 < selected < len(self.history) else None
            if request.get("kind", "review") == "review":
                export(request["path"], self.data, self.result, self.current, previous, self.check)
            else:
                deliver(request["path"], self.data, request["kind"], self.check)
            emit("saved", text=request["path"])
        elif action == "run":
            self.refresh(True)
        elif action == "retry":
            self.refresh()
        else:
            config = deepcopy(self.config)
            options = config.setdefault("overrides", {}).setdefault(config["case"], {})
            if action == "bom":
                config["bom"] = request["path"]
            elif action == "model" and request["role"] in ROLES:
                options.setdefault("files", {})[request["role"]] = request["path"]
            elif action == "height" and request["ref"] in self.data["board"]["components"]:
                source = request["source"].strip()
                if not source:
                    raise ValueError("请填写测量或规格来源")
                options.setdefault("heights", {})[request["ref"]] = dict(height=positive(request["value"]), source=source,
                                                                       binding=self.inputs.height_key)
            elif action == "design":
                options["design"] = settings(request["values"])
            elif action == "approve":
                key = request["channel"]
                group = self.data["packages"][key]
                approvals = options.setdefault("approvals", {})
                if request.get("revoke"):
                    approvals.pop(key, None)
                else:
                    source = request["source"].strip()
                    if group["issues"] or not source or request["digest"] != group["digest"]:
                        raise ValueError("请先解决阻断项，核对同版文件并填写验证依据")
                    approvals[key] = dict(digest=group["digest"], source=source, date=datetime.now().isoformat(timespec="seconds"))
            elif action == "tool":
                options["diameter"] = positive(request["value"])
            elif action == "reset":
                options.clear()
                config.pop("bom", None)
            else:
                raise ValueError("无效操作")
            self.config = config
            self.refresh(action not in ("bom", "reset", "design", "approve"))


def main():
    STORE.mkdir(parents=True, exist_ok=True)
    descriptor = sys.stdin.fileno()
    messages = queue.Queue()
    app = Session()
    def receive():
        import ctypes
        import msvcrt
        pipe = ctypes.c_void_p(msvcrt.get_osfhandle(descriptor))
        available = ctypes.c_ulong()
        buffer = b""
        active = threading.Event()
        try:
            while True:
                if not ctypes.windll.kernel32.PeekNamedPipe(pipe, None, 0, None, ctypes.byref(available), None):
                    break
                if not available.value:
                    time.sleep(.05)
                    continue
                chunk = os.read(descriptor,min(65536,available.value))
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n",1)
                    request = json.loads(line)
                    action = request["action"]
                    if action in ("aiCancel","home","open","case"):
                        active.set()
                        app.cancel.set()
                    if action=="aiCancel":
                        continue
                    active = threading.Event()
                    messages.put((request,active))
        finally:
            active.set()
            app.cancel.set()
            messages.put(None)
    threading.Thread(target=receive,daemon=True).start()
    last_error = ""
    while True:
        try:
            try:
                item = messages.get(timeout=1.25)
            except queue.Empty:
                app.poll()
                continue
            if item is None:
                break
            request, app.cancel = item
            last_error = ""
            if budget and request["action"] in ("open","case","aiStart","aiTrial","aiImportParts","aiParts","aiIdentify","aiBoardOnly","aiRun","aiExport","aiManual","aiFit","aiReplace","aiComplete","aiSuggestParts"):
                try:
                    budget.check(emit,True)
                except ValueError as error:
                    emit("aiDone")
                    emit("error", text=str(error))
                    continue
            app.handle(request)
        except Exception as error:
            text = str(error)[:350] or type(error).__name__
            if text != last_error:
                emit("error", text=text, stale=not app.ready)
                last_error = text


if __name__ == "__main__":
    main()
