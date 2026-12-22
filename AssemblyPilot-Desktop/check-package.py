from email.parser import BytesParser
import json
from pathlib import Path
import sys
from pilot_skills import SkillStore, TASKS
from analysis import digest


root = Path(sys.argv[1]).resolve()
source = Path(__file__).resolve().parent
assert root == Path(sys.executable).resolve().parents[1]
assert {entry.name for entry in root.iterdir() if entry.is_dir()}=={"engine","ui","runtime","skills"}
for relative in ("skills","engine"):
    for path in (source/relative).rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            assert digest(root/path.relative_to(source))==digest(path),path
assert {item.name for item in (root/"engine").iterdir()}==(
    {item.name for item in (source/"engine").glob("*.py")} |
    {"eda.py","sweep.py","intake.py","acceptance02.py","acceptance03.py","planner02.py","planner03.py"})
assert {item.relative_to(root/"skills") for item in (root/"skills").rglob("*")}=={
    item.relative_to(source/"skills") for item in (source/"skills").rglob("*")}
skills = SkillStore(root).list()
assert tuple(item["id"] for item in skills)==TASKS
notices = (root/"THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
for item in skills:
    assert item["licenseText"].strip() in notices and item["source"].split("/blob/")[0] in notices
for path in root.rglob("*"):
    if not path.is_file():
        continue
    assert path.suffix.lower() not in {".step",".stp",".eprj3",".epcb2",".esch2",".key",".pfx",".env",".stl",".zip",".log"},path
    assert path.name not in {"projects.json","pilot-skills.json","service.json","record.json","PilotTest.exe","PilotTour.exe"},path
    if path.suffix.lower()==".pem":
        assert path.name=="cacert.pem" and b"PRIVATE KEY" not in path.read_bytes()
    if path.is_relative_to(root/"ui"):
        assert path.name in {"app.css","app.js","index.html","app.js.LEGAL.txt","tutorial.mp4"},path
packages = {}
for info in sorted((root/"runtime/packages").glob("*.dist-info")):
    metadata = BytesParser().parsebytes((info/"METADATA").read_bytes())
    files = [path.relative_to(root).as_posix() for path in info.rglob("*") if path.is_file() and
             path.name.lower().startswith(("license","licence","copying","notice"))]
    if metadata["Name"] in ("cadquery-ocp-proxy","cadquery-ocp-novtk"):
        files = [next((root/"runtime/packages").glob("ocp_gordon-*.dist-info/licenses/LICENSE")).relative_to(root).as_posix()]
    assert files,info.name
    packages[metadata["Name"]] = dict(version=metadata["Version"],licenseFiles=files)
for name in ("react","react-dom","three","lucide-react","scheduler"):
    info = json.loads((source/"node_modules"/name/"package.json").read_bytes())
    assert (root/(name+"-license.txt")).is_file()
    packages[name] = dict(version=info["version"],licenseFiles=[name+"-license.txt"])
packages["WebView2"] = dict(version="1.0.4402.50",licenseFiles=["WebView2-LICENSE.txt","WebView2-NOTICE.txt"])
packages["CPython"] = dict(version=sys.version.split()[0],licenseFiles=["runtime/LICENSE.txt"])
assert all((root/file).is_file() for item in packages.values() for file in item["licenseFiles"])
(root/"DEPENDENCIES.json").write_text(json.dumps(packages,indent=2),encoding="utf-8")
print("运行依赖",len(packages),"技能",len(skills),"安装包输入检查通过")
