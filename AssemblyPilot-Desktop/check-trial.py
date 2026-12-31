from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
import json
import math
import shutil
import struct
import sys
import unittest

from build123d import Box, Cylinder, Pos, Rot, export_step
from analysis import find_project, read
from pilot_parts import ingest, inspect_step, source
from pilot_trial import rebuild, solve, frame, shaft_mate
from pilot_verify import verify
from pilot_limits import Budget
import worker


class TrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        worker.budget = Budget()
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        worker.STORE = cls.root/"data"
        worker.SETTINGS = worker.STORE/"projects.json"
        worker.emit = lambda *args,**kwargs:None
        cls.app = worker.Session()
        cls.app.open(find_project(Path("../KeyMini")))
        cls.space = worker.Workspace(cls.app,worker.STORE,worker.emit)
        cls.board = cls.space.data["board"]
        cls.hole = cls.board["holes"][0]["xy"]
        cls.spacer = cls.root/"Part001.step"
        cls.cap = cls.root/"Part002.stp"
        cls.tray = cls.root/"Part003.step"
        ring = Cylinder(2.5,6)-Cylinder(1.5,8)
        export_step(Pos(89,40,-7)*Rot(0,90,0)*ring,cls.spacer)
        export_step(Pos(28,70,46)*Box(3,3,2),cls.cap)
        width,depth = cls.board["size"]
        from board_model import outline
        center = outline(cls.board)
        base = Pos(*center,3)*Box(width+8,depth+8,10)-Pos(*center,5)*Box(width+4,depth+4,10)
        for hole in cls.board["holes"]:
            base -= Pos(*hole["xy"],0)*Cylinder(1.3,8)
        export_step(Pos(72,-17,8)*Rot(0,0,90)*base,cls.tray)

    def call(self,action,**kwargs):
        self.space.handle(dict(action=action,token=self.space.token,**kwargs))

    def hybrid_start(self,paths):
        self.space = worker.Workspace(self.app,self.root/self._testMethodName,worker.emit)
        self.call("aiImportParts",paths=list(map(str,paths)))
        self.call("aiTrial",single=True)
        return self.space.load(self.space.candidate)

    def test_hybrid(self):
        folder = self.root/"kit"
        models = folder/"Parts"
        models.mkdir(parents=True)
        sleeve = Cylinder(2.5,6)-Cylinder(1.5,7)
        for index in range(4):
            export_step(sleeve,models/f"Spacer-{index+1}.step")
        initial = self.hybrid_start(sorted(models.glob("*.step")))
        self.assertIn("Cover",initial["report"]["integrity"]["missing"])
        self.call("aiComplete",id=initial["id"],mode="kit")
        result = self.space.load(self.space.candidate)
        report = result["report"]
        self.assertFalse(report["issues"],report["issues"])
        self.assertFalse(report["integrity"]["missing"])
        self.assertFalse(report["integrity"]["review"])
        self.assertEqual(result["risks"],0,report["fit"])
        self.assertEqual(result["trial"]["poses"],initial["trial"]["poses"])
        self.assertNotIn("Spacer1",report["byLabel"])
        self.assertTrue({"Clamp1","Nut4","Washer2","Screw4","Cover","key_SW1","Base"}<=report["byLabel"].keys())
        self.assertEqual(result["params"]["openings"]["J1"]["face"],"top")
        self.assertEqual(len(report["motions"]),24)
        self.call("aiAccept")
        output = folder/"KeyMini-review.zip"
        self.call("aiExport",path=str(output))
        with ZipFile(output) as archive:
            self.assertIsNone(archive.testzip())
            self.assertTrue({"lid.step","mechanical.step","base.step","fasteners.step","Assembly.step"}<=set(archive.namelist()))
            saved = json.loads(archive.read("仅供评审.json"))
            self.assertEqual(saved["report"],report)
            self.assertFalse(saved["release"])
        self.call("aiTrial",single=True)
        again = self.space.load(self.space.candidate)
        self.assertEqual(report["byLabel"],again["report"]["byLabel"])
        self.assertFalse(again["report"]["issues"])
        if sample_output:
            shutil.copytree(Path("../KeyMini"),folder/"KeyMini")
            shutil.copyfile("混合装配.md",folder/"混合装配.md")
            shutil.copytree(folder,sample_output)

    def test_hybrid_ai(self):
        initial = self.hybrid_start([self.spacer])
        reply = dict(summary="补上盖和按键",parts=["Cover","key_SW1"])
        with patch.object(self.app.service,"ask",return_value=(reply,"JSON")) as ask:
            self.call("aiSuggestParts",id=initial["id"])
            self.assertNotIn(str(self.root),ask.call_args.args[1])
            self.assertEqual(initial["id"],self.space.candidate)
            with self.assertRaisesRegex(ValueError,"确认"):
                self.call("aiComplete",id=initial["id"],mode="ai")
            self.call("aiComplete",id=initial["id"],mode="ai",confirmed=True)
        result = self.space.load(self.space.candidate)
        self.assertIn("Cover",result["report"]["byLabel"])
        self.assertIn("Base",result["report"]["integrity"]["missing"])
        for invalid in (["Spacer1"],["Cover"],["NoSuchPart"],["Base","Base"]):
            with patch.object(self.app.service,"ask",return_value=(dict(reply,parts=invalid),"JSON")):
                with self.assertRaises(ValueError):
                    self.call("aiSuggestParts",id=result["id"])
        with self.assertRaises(ValueError):
            self.call("aiComplete",id=initial["id"],mode="kit")

    def test_hybrid_imported(self):
        initial = self.hybrid_start([self.tray,self.cap,self.spacer])
        with self.assertRaisesRegex(ValueError,"贯穿锁盖"):
            self.call("aiComplete",id=initial["id"],mode="kit")
        self.call("aiComplete",id=initial["id"],mode="local")
        report = self.space.load(self.space.candidate)["report"]
        self.assertFalse({"Base","key_SW1","Spacer1"} & report["byLabel"].keys())
        self.assertIn("Cover",report["byLabel"])
        self.assertTrue(any("分界面" in line for line in report["integrity"]["review"]))
        self.assertTrue(any("未露出" in line for line in report["integrity"]["review"]))

    def test_local(self):
        self.call("aiImportParts",paths=[str(path) for path in (self.spacer,self.cap,self.tray)])
        self.assertEqual([item["role"] for item in self.space.batch],["spacer","button","base"])
        self.call("aiTrial")
        record = self.space.load(self.space.candidate)
        trial = record["trial"]
        shapes = rebuild(self.space.root,trial["batch"],trial["poses"])
        box = shapes["M01"].bounding_box()
        self.assertLess(math.dist(list(box.center())[:2],self.hole),.001)
        self.assertAlmostEqual(box.max.Z,6,places=4)
        self.assertIn("4 组",trial["poses"]["M03"]["mate"])
        self.assertEqual(record["blocked"],0,record["report"]["issues"])
        self.assertEqual(record["unchecked"],0,record["report"]["issues"])
        self.assertEqual(len(record["report"]["motions"]),4)
        self.assertFalse(record["release"])
        self.call("aiAccept")
        restored = worker.Workspace(self.app,worker.STORE,worker.emit)
        self.assertEqual(restored.load(restored.state["current"])["trial"],trial)
        output = self.root/"trial.zip"
        self.call("aiExport",path=str(output))
        with ZipFile(output) as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn("mechanical.step",archive.namelist())
            self.assertEqual(json.loads(archive.read("仅供评审.json"))["trial"],trial)
        self.call("aiBoardOnly")
        self.assertNotIn("trial",self.space.load(self.space.candidate))
        self.call("aiExport",id=record["id"],path=str(output))
        with ZipFile(output) as archive:
            self.assertEqual(json.loads(archive.read("仅供评审.json"))["id"],record["id"])
        with self.assertRaises(ValueError):
            self.call("aiExport",id="gone",path=str(output))

    def test_constraints(self):
        self.call("aiImportParts",paths=list(map(str,[self.tray,self.spacer,self.spacer])))
        self.call("aiTrial",manual={"M01":{"target":"H2"},"M03":{"target":"H1"}})
        record = self.space.load(self.space.candidate)
        poses = record["trial"]["poses"]
        self.assertIn("4 组",poses["M01"]["mate"])
        self.assertNotEqual("H1",poses["M02"]["target"])
        self.assertEqual("H1",poses["M03"]["target"])
        self.call("aiReviewPart",id=record["id"],label="M01",confirmed=True)
        self.assertEqual(self.space.state["reviews"][record["id"]],["M01"])
        with self.assertRaisesRegex(ValueError,"无法配合"):
            self.call("aiTrial",manual={"M02":{"target":"SW1"}})
        with self.assertRaisesRegex(ValueError,"同类零件"):
            self.call("aiTrial",manual={"M02":{"target":"H1"},"M03":{"target":"H1"}})
        self.call("aiTrial",manual={"M01":{"role":"bracket","target":"H2"}})
        pose = self.space.load(self.space.candidate)["trial"]["poses"]["M01"]
        self.assertIn("4 组",pose["mate"])
        self.assertNotIn("顶面",pose["warning"])

    def test_management(self):
        self.call("aiImportParts",paths=[str(self.spacer)])
        self.call("aiParts",op="copy",ids=["M01"],count=3)
        self.assertEqual(len({item["instance"] for item in self.space.batch}),4)
        from pilot_trial import load_shape
        with patch("pilot_trial.load_shape",wraps=load_shape) as loading:
            self.call("aiTrial",single=True)
            self.assertEqual(loading.call_count,1)
        old = self.space.load(self.space.candidate)["trial"]
        self.assertEqual(len({pose["target"] for pose in old["poses"].values()}),4)
        self.call("aiImportParts",op="append",paths=[str(self.cap)])
        self.call("aiTrial",manual={"M01":{"locked":True}})
        trial = self.space.load(self.space.candidate)["trial"]
        self.assertEqual(trial["poses"]["M01"],old["poses"]["M01"])
        self.assertEqual(trial["poses"]["M05"]["target"],"SW1")
        self.assertTrue(self.space.board_cache["trial_pairs"])
        self.call("aiParts",op="remove",ids=["M02","M03"])
        self.assertEqual([item["id"] for item in self.space.batch],["M01","M04","M05"])
        self.call("aiParts",op="undo")
        self.assertEqual(self.space.batch,trial["batch"])
        self.call("aiImportParts",op="replace",id="M01",paths=[str(self.cap)])
        self.assertEqual(self.space.batch[0]["instance"],old["batch"][0]["instance"])
        with self.assertRaisesRegex(ValueError,"先试装"):
            self.call("aiTrial",manual={"M01":{"locked":True}})
        with self.assertRaises(ValueError):
            self.call("aiParts",op="copy",ids=["M01"],count=21)
        self.assertEqual(len(self.space.batch),5)

    def test_replacement_refreshes_role(self):
        self.call("aiImportParts",paths=[str(self.spacer)])
        self.call("aiTrial",single=True)
        self.assertEqual(self.space.load(self.space.candidate)["trial"]["poses"]["M01"]["role"],"spacer")
        self.call("aiImportParts",op="replace",id="M01",paths=[str(self.cap)])
        self.call("aiTrial",single=True)
        trial = self.space.load(self.space.candidate)["trial"]
        self.assertEqual(trial["recognized"]["M01"]["role"],"button")
        self.assertEqual(trial["poses"]["M01"]["target"],"SW1")

    def test_identify_only(self):
        self.call("aiImportParts",paths=[str(self.spacer)])
        previous = self.space.candidate
        identified = dict(summary="孔位建议",patch=dict(M01=dict(role="spacer",target="H3")))
        with patch.object(self.app.service,"ask",return_value=(identified,"JSON")) as ask:
            self.call("aiIdentify")
            self.assertEqual(previous,self.space.candidate)
            self.call("aiTrial",single=True)
            self.assertEqual(ask.call_count,1)
        trial = self.space.load(self.space.candidate)["trial"]
        self.assertEqual(trial["poses"]["M01"]["target"],"H3")
        self.assertEqual(len(trial["attempts"]),1)

    def test_isolated_reader(self):
        from pilot_parts import inspect_large
        info = inspect_large(self.spacer,self.board["size"],self.app.cancel_check)
        self.assertEqual(info["solids"],1)
        self.assertTrue(any(axis["inner"] for axis in info["axes"]))

    def test_sample(self):
        folder = self.root/"sample"
        shutil.copytree(Path("../KeyMini"),folder/"KeyMini")
        models = folder/"Parts"
        models.mkdir()
        for index,model in enumerate([self.tray,*([self.spacer]*4),self.cap],1):
            shutil.copyfile(model,models/f"Part{index:02}.step")
        sample = worker.Session()
        sample.open(find_project(folder/"KeyMini"))
        space = worker.Workspace(sample,worker.STORE,worker.emit)
        space.handle(dict(action="aiImportParts",token=space.token,paths=list(map(str,sorted(models.glob("*.step"))))))
        space.handle(dict(action="aiTrial",token=space.token))
        result = space.load(space.candidate)
        self.assertFalse(result["report"]["issues"],result["report"]["issues"])
        self.assertEqual(len(result["report"]["motions"]),7)
        self.assertEqual(result["fitCount"],0)
        self.assertEqual({pose["target"] for pose in result["trial"]["poses"].values() if pose["role"]=="spacer"},
                         {"H1","H2","H3","H4"})
        if sample_output:
            shutil.copyfile("批量试装.md",folder/"批量试装.md")
            shutil.copytree(folder,sample_output)
            print("已复验试装样例",sample_output)

    def test_remote(self):
        first = dict(summary="初始错误定位",patch=dict(M01=dict(role="button",target="SW1"),M02=dict(role="button",target="SW1")))
        second = dict(summary="改为隔柱",patch=dict(M01=dict(role="spacer",target="H2"),M02=dict(role="button",target="SW1")))
        with patch.object(self.app.service,"ask",side_effect=[(first,"JSON"),(second,"JSON")]) as ask:
            self.call("aiImportParts",paths=[str(self.spacer),str(self.cap)])
            self.assertFalse(ask.called)
            self.call("aiTrial",remote=True)
            self.assertEqual(ask.call_count,2)
            payload = json.loads(ask.call_args.args[1])
            self.assertNotIn(str(self.root),str(payload))
            self.assertTrue(payload["previous"]["issues"])
        result = self.space.load(self.space.candidate)
        self.assertEqual(result["trial"]["chosen"],2)
        self.assertEqual(result["trial"]["poses"]["M01"]["target"],"H2")
        self.assertEqual(result["blocked"],0)
        self.call("aiTrial",single=True,manual={"M02":{"yaw":90}})
        local = self.space.load(self.space.candidate)["trial"]["poses"]
        self.assertEqual(local["M01"]["target"],"H2")
        self.assertEqual(local["M02"]["angles"][-1],90)
        previous = self.space.candidate
        with patch.object(self.app.service,"ask",return_value=({"summary":"","patch":{"M03":{}}},"JSON")):
            with self.assertRaises(ValueError):
                self.call("aiTrial",remote=True)
        self.assertEqual(self.space.candidate,previous)

    def test_stl(self):
        path = self.root/"Keycap.stl"
        corners = [(0,0,0),(2,0,0),(0,2,0),(0,0,2)]
        path.write_bytes(bytes(80)+struct.pack("<I",4)+b"".join(
            struct.pack("<12fH",0,0,0,*corners[first],*corners[second],*corners[third],0)
            for first,second,third in [(0,2,1),(0,1,3),(0,3,2),(1,2,3)]))
        self.call("aiImportParts",paths=[str(path)])
        self.call("aiTrial")
        result = self.space.load(self.space.candidate)
        self.assertGreater(result["unchecked"],0)
        self.assertFalse(result["report"]["motions"])
        self.assertTrue(result["report"]["demo"])
        snapshot = source(self.space.root,self.space.batch[0])
        snapshot.write_bytes(b"damaged")
        with self.assertRaises(ValueError):
            self.call("aiExport",path=str(self.root/"invalid.zip"))

    def test_guards(self):
        self.call("aiImportParts",paths=[str(self.spacer)])
        with self.assertRaises(ValueError):
            self.call("aiTrial",manual={"M01":{"offset":[0,0,math.inf]}})
        with self.assertRaises(ValueError):
            self.call("aiImportParts",paths=[str(self.cap)]*25)
        previous = read(self.space.root/"batch.json")
        self.app.cancel.set()
        try:
            with self.assertRaises(ValueError):
                ingest(self.space.root,[str(self.cap)],self.board,self.app.cancel_check,print)
        finally:
            self.app.cancel.clear()
        self.assertEqual(read(self.space.root/"batch.json"),previous)

    def test_resume(self):
        self.call("aiImportParts",paths=[str(self.cap)])
        with patch.object(self.space,"commit",side_effect=ValueError("中断")):
            with self.assertRaises(ValueError):
                self.call("aiTrial",manual={"M01":{"yaw":90}})
        with patch.object(self.app.service,"ask",side_effect=AssertionError("恢复不应请求 AI")):
            self.call("aiTrial",resume=True)
        result = self.space.load(self.space.candidate)
        self.assertEqual(result["trial"]["poses"]["M01"]["angles"][-1],90)
        self.assertEqual(read(self.space.root/"trial-progress.json"),{})

    def test_side_path(self):
        groups = dict(board=dict(PCB=Box(12,12,1)),mechanical=dict(
            shelf=Pos(0,0,6)*Box(10,10,1),part=Pos(0,0,2)*Box(4,4,2)))
        plan = [dict(id=label,title=label,directions=["+Z","+X"]) for label in ("board","shelf","part")]
        report = verify(groups,{},[],6.4,trial=plan)
        self.assertEqual(report["blocked"],0)
        self.assertGreater(report["motions"][-1]["offset"][0],0)
        self.assertEqual(report["alternatives"][0]["phase"],"装入路径 +Z")

    def test_shaft_mate(self):
        knob = Pos(9,6,6)*Cylinder(8,10)-Pos(9,6,3)*Cylinder(3.5,8)
        local = frame(inspect_step(knob,lambda:None),"knob",{},0)
        shaft = Pos(30,20,13)*Cylinder(3,8)
        gap,negative_depth,shift,height = shaft_mate(shaft,local)
        self.assertAlmostEqual(gap,.5)
        self.assertAlmostEqual(negative_depth,-5.9,places=4)
        self.assertEqual(shift,[21,14])
        self.assertAlmostEqual(height,10.1,places=4)
        self.assertIsNone(shaft_mate(Cylinder(4,8),local))

    def test_rotation_optimization(self):
        part = self.root/"button.step"
        export_step(Box(12,2,2),part)
        self.call("aiImportParts",paths=[str(part)])
        parts = {"PCB_"+self.space.data["name"]:Box(30,30,1),"SW1":Pos(0,0,2)*Box(3,3,3),
                 "obstacle":Pos(5,0,3)*Box(2,2,5)}
        cache = dict(parts=(parts,{},[]),bounds={label:shape.bounding_box() for label,shape in parts.items()})
        _,report,trial = solve(self.space,self.space.batch,self.space.initial,cache,{})
        self.assertGreater(trial["attempts"][0]["blocked"],0)
        self.assertEqual(report["blocked"],0)
        self.assertEqual(trial["poses"]["M01"]["angles"][-1],90)

    def test_pcb_in_batch(self):
        with self.assertRaisesRegex(ValueError,"主板 STEP"):
            self.call("aiImportParts",paths=[str(Path("../KeyMini/KeyMini-PCBA.step"))])

    def test_classification(self):
        path = self.root/"P77.step"
        path.write_bytes(Path("../AssemblyPilot-R03/stage0/STEP/08a_key.step").read_bytes())
        self.call("aiImportParts",paths=[str(path)])
        self.assertEqual(self.space.batch[0]["role"],"button")
        self.call("aiTrial")
        result = self.space.load(self.space.candidate)
        self.assertEqual(result["trial"]["poses"]["M01"]["target"],"SW1")


sample_output = None
if __name__=="__main__":
    if len(sys.argv)>2 and sys.argv[1]=="--sample":
        sample_output = Path(sys.argv[2]).resolve()
        del sys.argv[1:3]
    unittest.main(verbosity=2)
