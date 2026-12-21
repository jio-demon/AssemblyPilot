import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import acceptance02
import acceptance03
import planner03
from analysis import Inputs, calculate, find_project, mesh
from review import summary, export

sys.modules["planner"] = planner03
with TemporaryDirectory() as folder:
    store = Path(folder)
    for version, rules in [("02", acceptance02), ("03", acceptance03)]:
        root = Path("../AssemblyPilot-R"+version).resolve()
        project = find_project(root)
        cases = root/"stage0/cases"
        def run(file, override=None):
            return calculate(file, root/"reports", override)
        results = {}
        for scenario in ("C", "C2", "D1", "D2", "A", "B"):
            inputs = Inputs(project, dict(case=scenario), store)
            result = inputs.solve()
            results[scenario] = result
            assert inputs.existing()["status"] == result["status"], result["issues"]
            if scenario in ("C", "C2"):
                for role, file in inputs.files.items():
                    assert mesh(file, inputs.hashes[role], store)
                data = inputs.data()
                assert data["capture"] and data["drc"]
                record = summary(data, result, "本次复验", "测试")
                path = store/f"{version}-{scenario}.zip"
                export(path, data, result, record, None, lambda: None)
                with ZipFile(path) as archive:
                    assert "仅供评审" in archive.read("仅供评审.html").decode()
                    assert json.loads(archive.read("复验记录.json"))["result"]["release"] is False
            if scenario == "C2":
                inputs.tool = 10
                assert inputs.solve()["status"] == "infeasible_within_declared_scope"
        verification = rules.verify(results, cases, run)
        checks = verification["checks"]
        print(version, sum(checks.values()), "/", len(checks), verification.get("error", ""))
        assert all(checks.values()), [name for name, passed in checks.items() if not passed]
