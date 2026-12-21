import json
import math
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import ezdxf
from build123d import import_step

import worker
from analysis import find_project
from assist import CATALOG_COLUMNS, match_catalog
from delivery import deliver, packages, table


def reject(callback):
    try:
        callback()
    except ValueError:
        return
    raise AssertionError("不应允许导出或放行")


def session(root, case):
    app = worker.Session()
    project = find_project(root)
    app.settings[str(project)] = dict(case=case)
    app.open(project)
    return app


def verify_reference(file, folder):
    with ZipFile(file) as archive:
        assert archive.testzip() is None
        archive.extractall(folder)
    files = folder/"结构参考"
    drawing = ezdxf.readfile(files/"板框与孔位.dxf")
    assert len(drawing.modelspace().query('CIRCLE[layer=="HOLES"]')) == 5
    assert len(drawing.modelspace().query('CIRCLE[layer=="TOOL"]')) == 1
    shape = import_step(files/"简化板卡.step")
    assert shape.is_valid and abs(shape.volume-(110*66-5*math.pi*1.45**2)*1.6000476) < .05
    envelope = import_step(files/"内腔空间包络.step")
    assert envelope.is_valid and abs(envelope.bounding_box().size.Z-36.1) < .001


def verify_review(app, folder):
    data = app.data
    design = data["design"]
    assert design["peak"] == "ENC1" and design["access"] == 8.4
    assert design["hardware"]["engagement"] == 2.4 and design["hardware"]["clearance"] == .2
    assert all(group["issues"] and not group["approved"] for group in data["packages"].values())
    assert not data["whole"] and len(data["packages"]) == 5
    for kind in [*data["packages"], "all"]:
        reject(lambda:deliver(folder/"拦截.zip", data, kind, app.check))
        assert not (folder/"拦截.zip").exists()
    for kind, name in [("reference","结构参考"),("checklist","五类清单")]:
        file = folder/f'{data["name"]}-C2-{name}-仅供评审.zip'
        app.handle(dict(action="export",kind=kind,path=str(file),snapshot=data["snapshot"]))
        reject(lambda:deliver(file, data, kind, app.check))
        if kind == "reference":
            verify_reference(file, folder/data["name"])
        else:
            with ZipFile(file) as archive:
                assert archive.testzip() is None
                assert len([path for path in archive.namelist() if path.endswith("核对清单.json")]) == 5
                assert not any(path.lower().endswith((".step",".zip",".xlsx",".stl")) for path in archive.namelist())
                if data["name"] == "PanelR03":
                    assert "C18212168" in archive.read("LCSC/单套物料核对表.csv").decode("utf8")
        if "--samples" in sys.argv:
            target = Path("samples")/file.name
            with target.open("xb") as stream:
                stream.write(file.read_bytes())
    print(data["name"], design["inner"], design["advice"])


def verify_category(folder):
    root = folder/"independent"
    source = Path("../AssemblyPilot-R03")
    for group in ("BOM","stage0","reports"):
        shutil.copytree(source/group, root/group)
    project = find_project(root)
    uid = next(iter(json.loads(project.read_text(encoding="utf-8-sig"))["profile"]["pcbs"]))
    for file in (project, *project.parent.glob("pcb/*.epcb2")):
        file.write_bytes(file.read_bytes().replace(uid.encode(), b"0123456789abcdef"))
    project.rename(project.with_name("TestFixture.eprj3"))
    app = session(root,"")
    smt = root/"Manufacturing/SMT"
    smt.mkdir(parents=True)
    (smt/"BOM.csv").write_bytes(table([["位号","型号"],["U1","TEST"]]))
    (smt/"CPL.csv").write_bytes(table([["位号","X","Y","角度","板面"],["U1",1,1,0,"Top"]]))
    app.poll()
    app.poll()
    assert app.data["packages"]["SMT"]["issues"] == ["需同版 EDA 回读和 PCB DRC 通过记录"]
    smt_key = app.data["packages"]["SMT"]["digest"]
    group = app.data["packages"]["LCSC"]
    assert not group["issues"] and not group["approved"]
    request = dict(action="approve", channel="LCSC", digest=group["digest"],snapshot=app.data["snapshot"])
    reject(lambda:app.handle(dict(**request,source=" ")))
    app.handle(dict(**request,source="临时测试记录"))
    assert app.data["packages"]["LCSC"]["approved"] and not app.data["whole"]
    output = folder/"独立验证.zip"
    deliver(output, app.data, "LCSC", app.check)
    with ZipFile(output) as archive:
        assert len([name for name in archive.namelist() if "原文件/" in name]) == 1
        assert archive.read("LCSC/原文件/"+app.inputs.bom.name) == app.inputs.bom.read_bytes()
    original = app.inputs.bom.read_bytes()
    app.inputs.bom.write_bytes(original.replace(b"C18212168", b"C18212167"))
    reject(lambda:deliver(folder/"过期.zip",app.data,"LCSC",app.check))
    assert not (folder/"过期.zip").exists()
    app.poll()
    app.poll()
    group = app.data["packages"]["LCSC"]
    assert group["stale"] and not group["approved"]
    assert app.data["packages"]["SMT"]["digest"] == smt_key
    print("独立分项确认、归集及改版拦截通过")
    pcb = root/"Manufacturing/PCB"
    pcb.mkdir()
    with ZipFile(pcb/"test.zip","w") as archive:
        for ext in ("GTL","GBL","GKO","DRL"):
            archive.writestr("test."+ext, "fixture")
    cad = root/"Manufacturing/CAD"
    cad.mkdir()
    shutil.copyfile(root/"stage0/STEP/01_base.step",cad/"test.step")
    app.poll()
    app.poll()
    data = app.data
    data["drc"] = True
    data["design"]["warnings"] = []
    data["design"]["config"]["source"] = "测试数据"
    for index,entry in enumerate(data["design"]["hardware"]["items"]):
        entry["code"] = f"TEST{index}"
    result = dict(status="feasible")
    groups = packages(app.inputs,data,result)
    assert all(not group["issues"] for group in groups.values()), groups
    app.inputs.approvals = {key:dict(digest=group["digest"],source="测试记录") for key,group in groups.items()}
    data["packages"] = packages(app.inputs,data,result)
    for key,group in data["packages"].items():
        output = folder/f"{key}.zip"
        deliver(output,data,key,app.check)
        with ZipFile(output) as archive:
            assert archive.testzip() is None
            assert all("/" not in name or name.startswith(key+"/") for name in archive.namelist())
            for item in group["files"]:
                assert archive.read(key+"/原文件/"+item["name"]) == Path(item["path"]).read_bytes()
    reject(lambda:deliver(folder/"未放行.zip",data,"all",app.check))
    data["whole"] = True
    deliver(folder/"test-all.zip",data,"all",app.check)
    with ZipFile(folder/"test-all.zip") as archive:
        assert all(key+"/核对清单.json" in archive.namelist() for key in groups)
    print("五类文件归集和独立导出、整机门槛与合包通过（模拟验证数据）")


with TemporaryDirectory() as directory:
    folder = Path(directory)
    worker.STORE = folder/"store"
    worker.SETTINGS = worker.STORE/"projects.json"
    worker.emit = lambda *args, **kwargs: None
    worker.mesh = lambda *args: []
    for revision in ("02","03"):
        root = Path("../AssemblyPilot-R"+revision)
        app = session(root,"C2")
        verify_review(app, folder)
    catalog = folder/"catalog.csv"
    catalog.write_bytes(table([CATALOG_COLUMNS, ["螺钉","TEST1","M2.5",10,"","","","测试"],
                               ["螺钉","TEST2","M2.5",14,"","","","测试"],
                               ["隔套","TEST3","",6,6,2.9,"","测试"]]))
    assert {row["code"] for row in match_catalog(catalog,app.data["design"])["items"]} == {"TEST1","TEST3"}
    app.handle(dict(action="design",snapshot=app.data["snapshot"],values=dict(thread=3,kind="post")))
    assert len(app.data["design"]["hardware"]["warnings"]) >= 2
    app.handle(dict(action="design",snapshot=app.data["snapshot"],values=dict(kind="post",length=4)))
    assert app.data["design"]["hardware"]["engagement"] == 2.4
    app = session(root,"D1")
    assert "J1" in app.data["design"]["unknown"] and app.data["suggestions"]["J1"][0]["height"] == 8.5
    assert app.data["design"]["heights"].get("J1") is None
    app = session(root,"")
    assert len(app.data["design"]["unknown"]) == 17 and not app.data["case"]
    verify_category(folder)
