import argparse
import json
import shutil
from pathlib import Path
from time import perf_counter
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import worker
from analysis import Inputs, find_project
from eda import source_files
from pcb_change import preview


def test_badge(project, native, output, export):
    started = perf_counter()
    meshes = {}

    def log(*args):
        print(f"{perf_counter()-started:.2f}s", *args, flush=True)

    def event(kind, **payload):
        if kind == "aiProgress":
            log(payload["text"])
        if kind == "aiMesh":
            meshes[payload["role"]] = len(payload["parts"])

    source = source_files(project)
    worker.STORE = output
    worker.SETTINGS = output/"projects.json"
    worker.emit = event
    if native:
        capture = Inputs(project, {}, output).local_capture
        capture.mkdir(parents=True)
        for name in ("capture.json", "eda.step"):
            shutil.copyfile(native/name, capture/name)
    app = worker.Session()
    app.open(project)
    assert app.data["capture"] == bool(native)
    assert preview(project, [dict(kind="outline", width=100, height=55)])["issues"]
    space = worker.Workspace(app, output, event)
    board = space.data["board"]
    assert board["size"] == [96.52, 49.53] and abs(board["cornerRadius"]-3.302)<1e-6
    assert set(board["markings"]) == {"U6"} and len(board["components"]) == 294
    assert len(space.initial["openings"]) == 3
    if native:
        assert space.original.keys() == board["components"].keys() | {"PCB"}, space.notes
    else:
        assert not space.original
        assert space.catalog["LED1"]["size"][:2] == [1, .5]
        assert space.catalog["U1"]["size"][:2] == [7, 7]
    log("STEP 匹配含板体", len(space.original), "DRC", space.data["drc"])
    space.show()
    context = space.context(space.load(""), {}, "assembly")
    log("上下文 UTF-8 字节数", len(json.dumps(context,ensure_ascii=False).encode()))
    space.handle(dict(action="aiManual", token=space.token, patch={}, full=True))
    record = space.load(space.candidate)
    log("网格", meshes, "受阻", record["blocked"], "待复核", record["unchecked"])
    log("提示",record["notes"],"问题",record["report"]["issues"][:6])
    assert meshes["board"] == 295 and sum(meshes.values()) == len(record["report"]["byLabel"])
    assert len(record["evidence"]) == 294 and all(item["review"] for item in record["evidence"].values())
    assert not record["release"] and not list(space.root.rglob("*.step"))
    log("首次预览完成，开始智能外壳")
    space.handle(dict(action="aiFit", token=space.token))
    fitted = space.load(space.candidate)
    assert fitted["meshes"]["board"] == record["meshes"]["board"]
    assert fitted["params"]["openings"]["J1"]["face"] == "front"
    assert any(ref.startswith("LED") for ref in fitted["params"]["openings"])
    assert meshes.get("supports")==4
    assert fitted["blocked"]==record["blocked"] and fitted["unchecked"]==0
    assert fitted["risks"]==0
    log("智能外壳",fitted["params"]["openings"],fitted["notes"],fitted["report"]["issues"][:6])
    log("公差风险",fitted["risks"])
    if export:
        space.handle(dict(action="aiExport",token=space.token,path=str(output/"review.zip")))
        with ZipFile(output/"review.zip") as archive:
            assert archive.testzip() is None
            log("整机 STEP",archive.getinfo("Assembly.step").file_size,"字节")
    assert source == source_files(project)
    log("模型目录", space.root/space.candidate)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="四层徽章板回归，工程与客户端回读资料另备")
    parser.add_argument("project", type=Path)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
        test_badge(find_project(args.project), args.native, args.output.resolve(), args.export)
    else:
        with TemporaryDirectory() as temp:
            test_badge(find_project(args.project), args.native, Path(temp), args.export)
