import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from analysis import find_project, material_records, read
import worker


def expect_error(callback):
    try:
        callback()
    except ValueError:
        return
    raise AssertionError("应当阻止过期结果")


with TemporaryDirectory(prefix="复验-") as directory:
    folder = Path(directory)
    worker.STORE = folder/"store"
    worker.SETTINGS = worker.STORE/"projects.json"
    worker.emit = lambda *args, **kwargs: None
    app = worker.Session()
    root = folder/"终端 副本"
    original = Path("../AssemblyPilot-R03")
    for group in ("stage0", "reports", "BOM"):
        shutil.copytree(original/group, root/group)
    project = find_project(root)
    app.open(project)
    assert not app.inputs.case and app.data["cases"] and app.current["status"] == "missing"
    app.handle(dict(action="case", case="C"))
    assert app.current["status"].startswith("infeasible")
    app.handle(dict(action="case", case="C2"))
    assert app.data["bore"] == 9 and app.data["clearance"] == 1.3
    assert len(app.data["bom"]) == 13 and not app.data["notes"]
    assert "空支架" in app.current["steps"][0]
    assert "屏幕 CN1 垂直插入 J1" in app.current["steps"]
    assert "M7 深套筒进退" in app.current["steps"]
    assert len(app.current["findings"]) == 1
    path = folder/"评审.zip"
    request = dict(action="export", snapshot=app.inputs.all_key, path=str(path))
    app.handle(request)
    with ZipFile(path) as archive:
        assert len(archive.namelist()) == 5
        assert len(json.loads(archive.read("版本差异.json"))["已解决"]) == 2
    expect_error(lambda:app.handle(request))
    carrier = app.inputs.files["carrier"]
    prior = carrier.read_bytes()
    carrier.write_bytes((carrier.parent/"06_carrier_C.step").read_bytes())
    expect_error(app.check)
    app.poll()
    assert not app.ready
    original_compute = worker.compute
    def change_during_computation(*args):
        value = original_compute(*args)
        carrier.write_bytes(prior)
        return value
    worker.compute = change_during_computation
    expect_error(app.poll)
    worker.compute = original_compute
    app.poll()
    app.poll()
    assert app.ready and app.current["status"] == "reorder"
    assert app.current["snapshot"] == request["snapshot"]
    carrier.rename(carrier.with_suffix(".bak"))
    app.poll()
    app.poll()
    assert app.current["status"] == "missing"
    expect_error(lambda:app.handle({**request, "path":str(folder/"过期.zip")}))
    carrier.with_suffix(".bak").rename(carrier)
    app.poll()
    app.poll()
    assert app.current["status"] == "reorder"
    saved_count = len(app.history)
    carrier.touch()
    app.poll()
    assert len(app.history) == saved_count
    app.handle(dict(action="tool", value=10))
    assert app.current["status"].startswith("infeasible")
    other = worker.Session()
    other.open(project)
    assert other.data["tool"] == 10 and other.current["status"].startswith("infeasible")
    other.handle(dict(action="reset"))
    assert other.data["tool"] == 6.4 and other.current["status"] == "reorder"
    assert other.current["origin"] == "复验缓存"
    other.handle(dict(action="height", ref="J1", value=1, source="负例测试"))
    assert other.current["status"] == "review"
    other.handle(dict(action="reset"))
    previous = read(project)
    project.write_text(json.dumps(previous, indent=3), encoding="utf8")
    other.poll()
    other.poll()
    assert not other.data["capture"] and other.current["status"] == "missing"
    for path in [*Path("../outputs").glob("*/R02-*.xlsx"), *(root/"BOM").glob("*.xlsx")]:
        rows = material_records(path)
        assert len(rows) == (11 if path.name.startswith("R02") else 13), path.name
        assert any("R4" in row["refs"] for row in rows)
        print(path.name, len(rows))
    print("工程改版、连续保存、断链恢复、历史、尺寸、BOM 与评审导出通过")
