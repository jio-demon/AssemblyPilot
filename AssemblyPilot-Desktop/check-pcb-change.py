"""KeyMini regression checks. Never launches LCEDA or changes the sample."""

import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from engine import pcb_change as pcb


SAMPLE = Path(__file__).resolve().parents[1] / "KeyMini"
MOVE = {"kind": "component", "ref": "J1", "dx": 1, "dy": 0}
SIZE = {"kind": "outline", "width": 54, "height": 32}


def snapshot(folder):
    return {file.relative_to(folder): file.read_bytes() if file.is_file() else None
            for file in folder.rglob("*")}


def records(file):
    active = False
    result = {}
    for line in file.read_text(encoding="utf-8-sig").splitlines():
        if not line:
            continue
        header, body = line.removesuffix("|").split("||", 1)
        header = json.loads(header)
        body = json.loads(body) if body else None
        if header["type"] == "DOCHEAD":
            active = body["docType"] == "PCB"
        elif active:
            key = header["type"], header["id"]
            if header["ticket"] > result.get(key, (-1,))[0]:
                result[key] = header["ticket"], body
    return result


class CaptureFailure(RuntimeError):
    pass


class ChangeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="ap-check-pcb-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "原板"
        shutil.copytree(SAMPLE, self.source)
        self.project = self.source / "KeyMini.eprj3"
        self.relative = Path("pcb/Panel.epcb2")
        self.file = self.source / self.relative
        self.destination = self.root / "评审副本"
        self.original = snapshot(self.source)
        self.board = pcb.eda.read_design(self.project)
        self.hole = dict(kind="hole", id=self.board["holes"][0]["id"], dx=.25, dy=-.5)

    def tearDown(self):
        self.assertEqual(snapshot(self.source), self.original)
        self.assertFalse(list(self.root.glob("ap-pcb-*")))

    def apply(self, changes, mode="layout", destination=None, executable=None):
        result = pcb.apply_copy(self.project, changes, mode, destination or self.destination, executable)
        json.dumps(result, allow_nan=False)
        self.assertIsInstance(result["summary"], str)
        self.assertIsInstance(result["issues"], list)
        self.assertTrue(all(isinstance(issue, str) for issue in result["issues"]))
        self.assertFalse(result["release"])
        return result

    def rejected(self, result):
        self.assertTrue(result["issues"], result)
        self.assertFalse(result["path"])
        self.assertFalse(self.destination.exists())

    def test_preview_and_layout(self):
        changes = [dict(MOVE, dy=-.4), self.hole, SIZE]
        before = snapshot(self.root)
        result = pcb.preview(self.project, changes)
        json.dumps(result, allow_nan=False)
        self.assertEqual(result["issues"], [])
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(result["size"], [54, 32])
        self.assertEqual(result["affectedNets"], ["3V3", "GND", "KEY"])
        self.assertEqual(result["drcStatus"], "未检查")
        self.assertEqual(result["diffs"][0]["before"], [7.5, 15])
        self.assertEqual(result["diffs"][0]["after"], [8.5, 14.6])
        self.assertEqual(result["diffs"][-1]["before"], [50, 30])
        self.assertEqual(result["diffs"][-1]["after"], [54, 32])
        with patch.object(pcb.eda, "capture", side_effect=AssertionError) as capture:
            result = self.apply(changes)
            capture.assert_not_called()
        self.assertEqual(result["issues"], [])
        self.assertIsNone(result["drc"])
        self.assertEqual(result["reconnected"], 0)
        copied = Path(result["path"])
        self.assertEqual(copied, self.destination / self.project.name)
        design = pcb.eda.read_design(copied)
        self.assertEqual(design["source"], result["copySource"])
        self.assertNotEqual(design["source"], self.board["source"])
        self.assertEqual(design["uuid"], self.board["uuid"])
        for actual, expected in ((design["components"]["J1"]["xy"], [8.5, 14.6]),
                                 (design["holes"][0]["xy"], [4.25, 3.5]), (design["size"], [54, 32])):
            for value, target in zip(actual, expected):
                self.assertAlmostEqual(value, target, places=5)
        original = self.original.copy()
        saved = snapshot(copied.parent)
        self.assertEqual(saved.pop(Path("原版待复核-KeyMini-PCBA.step")), original.pop(Path("KeyMini-PCBA.step")))
        self.assertTrue(saved.pop(self.relative).startswith(original.pop(self.relative)))
        self.assertEqual(saved, original)
        old, new = records(self.file), records(copied.parent / self.relative)
        self.assertEqual(old.keys(), new.keys())
        self.assertCountEqual([kind for kind, key in old if old[kind, key] != new[kind, key]],
                              ["COMPONENT", "ATTR", "PAD", "POLY"])
        key = next(key for key, (_, body) in old.items() if key[0] == "ATTR" and body["value"] == "J1")
        self.assertAlmostEqual((new[key][1]["x"] - old[key][1]["x"]) * .0254, 1, places=5)

    def test_route_and_repeat(self):
        result = self.apply([MOVE, SIZE, self.hole], "route")
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["reconnected"], 3)
        self.assertEqual(result["affectedNets"], ["3V3", "GND", "KEY"])
        self.assertEqual(result["drcStatus"], "未检查")
        old, new = records(self.file), records(self.destination / self.relative)
        changed = [key for key in old if key[0] == "LINE" and old[key] != new[key]]
        self.assertCountEqual([new[key][1]["netName"] for key in changed], ["3V3", "KEY", "GND"])
        for key in changed:
            previous, current = old[key][1].copy(), new[key][1].copy()
            self.assertAlmostEqual((current.pop("startX") - previous.pop("startX")) * .0254, 1, places=5)
            self.assertEqual(previous, current)
        again = pcb.apply_copy(Path(result["path"]), [dict(MOVE, dx=-1)], "route", self.root / "再次")
        self.assertEqual(again["issues"], [])
        self.assertEqual(records(self.root / "再次" / self.relative)[changed[0]][1], old[changed[0]][1])

    def test_two_components_and_shared_endpoint(self):
        result = self.apply([dict(MOVE, ref="R1", dx=.5), dict(MOVE, ref="C1", dx=0, dy=.5)], "route")
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["reconnected"], 5)
        self.assertEqual(result["affectedNets"], ["3V3", "GND", "KEY"])
        lines = records(self.destination / self.relative)
        self.assertAlmostEqual(lines["LINE", "920ede1f69fd3f06"][1]["endX"] * .0254, 16.5, places=5)
        self.assertAlmostEqual(lines["LINE", "4af1b51288169f5b"][1]["startY"] * .0254, 10.5, places=5)

    def test_hole_and_outline_do_not_claim_affected_nets(self):
        self.assertEqual(pcb.preview(self.project, [self.hole])["affectedNets"], [])
        self.assertEqual(pcb.preview(self.project, [SIZE])["affectedNets"], [])

    def test_non_panel_board_name(self):
        key = next(key for key in records(self.file) if key[0] == "META")
        self.append("META", key[1], dict(records(self.file)[key][1], title="CustomBoard"))
        index = json.loads(self.project.read_text(encoding="utf-8-sig"))
        index["profile"]["pcbs"][self.board["uuid"]]["title"] = "CustomBoard"
        self.project.write_text(json.dumps(index), encoding="utf-8")
        self.original = snapshot(self.source)
        executable = self.root / "lceda-pro.exe"
        executable.touch()

        def fake_capture(project, output, selected):
            capture = json.loads((self.source / "reports/capture.json").read_bytes())
            capture.update(source=pcb.eda.source_files(project), drc=True, details={"state": "passed"})
            capture["parts"][0][1] += 1 / .0254
            output.mkdir()
            shutil.copyfile(self.source / "reports/eda.step", output / "eda.step")
            (output / "capture.json").write_text(json.dumps(capture), encoding="utf8")

        with patch.object(pcb.eda, "capture", side_effect=fake_capture):
            self.assertEqual(pcb.eda.read_design(self.project)["name"], "CustomBoard")
            result = self.apply([MOVE], "route", executable=executable)
            self.assertEqual(result["issues"], [])
            self.assertEqual(result["drcStatus"], "通过")

    def test_invalid_inputs(self):
        for changes in ([], None, [MOVE, MOVE], [dict(MOVE, ref="J99")], [dict(MOVE, dx=True)],
                        [dict(MOVE, dx=float("nan"))], [dict(MOVE, dx=float("inf"))], [dict(MOVE, dx=-7)],
                        [dict(MOVE, dx=12.5, dy=-5)], [dict(self.hole, dx=-3)], [dict(self.hole, id="H1")],
                        [dict(self.hole, dx=42, dy=0)], [dict(self.hole, dx=3.5, dy=11)],
                        [dict(SIZE, width=46)], [dict(SIZE, height=0)], [dict(MOVE, kind="net")]):
            with self.subTest(changes=changes):
                preview = pcb.preview(self.project, changes)
                self.assertTrue(preview["issues"], preview)
                self.assertEqual(preview["affectedNets"], [])
                self.assertEqual(preview["drcStatus"], "未检查")
                self.rejected(self.apply(changes))
        self.rejected(self.apply([MOVE], "bad"))
        self.rejected(self.apply([MOVE], executable=self.project))

    def test_destination_protection(self):
        for destination in [self.source, self.project, self.source / "new", self.root]:
            self.rejected(self.apply([MOVE], destination=destination))
        self.destination.mkdir()
        sentinel = self.destination / "保留.txt"
        sentinel.write_text("keep")
        result = self.apply([MOVE])
        self.assertFalse(result["path"])
        self.assertTrue(result["issues"])
        self.assertEqual(snapshot(self.destination), {Path("保留.txt"): b"keep"})

    def append(self, kind, identifier, body):
        header = dict(type=kind, id=identifier, ticket=800)
        with self.file.open("ab") as stream:
            stream.write((json.dumps(header) + "||" + (json.dumps(body) if body else "") + "|\r\n").encode())
        self.original = snapshot(self.source)

    def test_deleted_line(self):
        self.append("LINE", "77326322fc27a3a8", None)
        self.rejected(self.apply([MOVE], "route"))
        self.assertEqual(self.apply([MOVE])["issues"], [])

    def test_route_cannot_disconnect_branch(self):
        self.append("LINE", "branch", dict(netName="KEY", layerId=1, width=12, startX=12/.0254,
                                           startY=15/.0254, endX=12/.0254, endY=14/.0254))
        result = self.apply([dict(MOVE, dx=0, dy=1.2)], "route")
        self.rejected(result)
        self.assertIn("分支", result["summary"])

    def test_route_cannot_cross_other_net(self):
        self.append("LINE", "obstacle", dict(netName="3V3", layerId=1, width=12, startX=12/.0254,
                                             startY=15.5/.0254, endX=12/.0254, endY=16.5/.0254))
        result = self.apply([dict(MOVE, dx=0, dy=1.2)], "route")
        self.rejected(result)
        self.assertIn("相交", result["summary"])

    def test_offset_outline_keeps_minimum_corner(self):
        identifier = "430370297d8580d3"
        outline = records(self.file)["POLY", identifier][1]
        outline["path"] = [-100, -50, "L", -100, 1200, 2000, 1200, 2000, -50, -100, -50]
        self.append("POLY", identifier, outline)
        result = self.apply([SIZE])
        self.assertEqual(result["issues"], [])
        saved = pcb.eda.read_design(Path(result["path"]))
        self.assertEqual(saved["outline"][0], (-100 * .0254, -50 * .0254))
        self.assertEqual(saved["outline"][1][0], saved["outline"][0][0])
        self.assertAlmostEqual(saved["size"][0], SIZE["width"], places=5)

    def test_locked_record(self):
        identifier = self.board["components"]["J1"]["id"]
        body = records(self.file)["COMPONENT", identifier][1]
        self.append("COMPONENT", identifier, dict(body, locked=True))
        self.rejected(self.apply([MOVE]))

    def test_unknown_fields_and_trailing_document(self):
        identifier = self.board["components"]["J1"]["id"]
        body = records(self.file)["COMPONENT", identifier][1]
        self.append("COMPONENT", identifier, dict(body, extra={"unknown": "保持||原值"}))
        self.append("DOCHEAD", "unused", dict(docType="SYMBOL", uuid="another"))
        result = self.apply([MOVE], "route")
        self.assertEqual(result["issues"], [])
        changed = self.destination / self.relative
        self.assertEqual(changed.read_bytes().splitlines()[-1], self.file.read_bytes().splitlines()[-1])
        self.assertEqual(records(changed)["COMPONENT", identifier][1]["extra"], {"unknown": "保持||原值"})

    def test_verification_failure(self):
        with patch.object(pcb._Log, "encode", return_value=self.file.read_bytes()):
            self.rejected(self.apply([MOVE]))
        with patch.object(pcb.eda, "source_files", side_effect=[self.board["source"], {}]):
            self.rejected(self.apply([MOVE]))

    def test_mock_client(self):
        executable = self.root / "lceda-pro.exe"
        executable.touch()

        def fake_capture(project, output, selected):
            self.assertNotEqual(project.parent, self.source)
            self.assertEqual(selected, executable)
            capture = json.loads((self.source / "reports/capture.json").read_bytes())
            capture.update(source=pcb.eda.source_files(project), drc=passed)
            capture["details"] = dict(state="failed" if client_failure or not passed else "passed",
                                      violations=[{"rule": "Clearance", "expected": "0.2 mm"}]
                                      if client_failure or not passed else [])
            capture["parts"][0][1] += displacement / .0254
            output.mkdir()
            shutil.copyfile(self.source / "reports/eda.step", output / "eda.step")
            (output / "capture.json").write_text(json.dumps(capture), encoding="utf8")
            if client_failure:
                raise CaptureFailure("首轮检查失败，客户端保留诊断")

        with patch.object(pcb.eda, "capture", side_effect=fake_capture):
            displacement, passed, client_failure = 0, True, False
            error_result = self.apply([MOVE], "route", executable=executable)
            self.rejected(error_result)
            self.assertEqual(error_result["affectedNets"], ["3V3", "GND", "KEY"])
            self.assertEqual(error_result["diffs"][0]["after"], [8.5, 15])
            displacement, passed, client_failure = 1, False, False
            failed = self.apply([MOVE], "route", executable=executable)
            self.rejected(failed)
            self.assertIs(failed["drc"], False)
            self.assertEqual(failed["drcStatus"], "未通过")
            self.assertEqual(failed["affectedNets"], ["3V3", "GND", "KEY"])
            self.assertIn("Clearance", json.dumps(failed["details"]))
            displacement, passed, client_failure = 0, True, True
            lost = self.apply([MOVE], "route", executable=executable)
            self.rejected(lost)
            self.assertEqual(lost["drcStatus"], "回读失败")
            self.assertIn("首轮检查失败", lost["summary"])
            self.assertIn("Clearance", json.dumps(lost["details"]))
            displacement, passed, client_failure = 1, True, False
            result = self.apply([MOVE], "route", executable=executable)
            self.assertEqual(result["issues"], [])
            self.assertIs(result["drc"], True)
            self.assertEqual(result["drcStatus"], "通过")
            self.assertEqual(result["affectedNets"], ["3V3", "GND", "KEY"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
