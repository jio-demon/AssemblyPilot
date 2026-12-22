import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from analysis import Inputs, find_project
from eda import read_design, source_files
from pcb_change import apply_copy
from pilot_cad import DEFAULT, default_openings, geometry, merge
from pilot_verify import verify, write_models
from pilot_workspace import prepare, real_parts


if len(sys.argv)!=2:
    raise SystemExit("需要指定本机受信任的 lceda-pro.exe")
project = find_project(Path("../KeyMini"))
board = read_design(project)
changes = [dict(kind="component",ref="J1",dx=1,dy=0),dict(kind="outline",width=54,height=32),
           dict(kind="hole",id=board["holes"][0]["id"],dx=.25,dy=-.5)]
with TemporaryDirectory(prefix="ap-client-") as temp:
    folder = Path(temp)
    result = apply_copy(project,changes,"route",folder/"sample",Path(sys.argv[1]))
    print(result["summary"],result.get("details"))
    assert board["source"]==source_files(project)
    assert result["path"] and result["drc"] and result["newViolations"]==[]
    assert result["reconnected"]==3 and not result["disconnected"]
    inputs = Inputs(Path(result["path"]),{},folder/"store")
    data = prepare(inputs,inputs.data())
    assert data["capture"] and "PCB" in real_parts(data)[0]
    params = merge(data,DEFAULT,dict(openings=default_openings(data)))
    groups, evidence, notes, tools = geometry(data,params,True,{})
    report = verify(groups,tools,params["order"],params["driver"])
    print("客户端 STEP 复验",report["blocked"],report["unchecked"],notes)
    assert not report["issues"],report["issues"]
    assert "Assembly.step" in write_models(folder/"models",groups)
