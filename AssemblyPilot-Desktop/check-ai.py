from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import shutil
import socket
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import uuid
from zipfile import ZipFile

from analysis import find_project, read
from pilot_workspace import prepare, real_parts
from pilot_cad import DEFAULT, default_openings, geometry, merge
from pilot_verify import verify
from pilot_api import Service, endpoint
import worker


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(data)
        status, content = self.server.replies.pop(0)
        if status=="slow":
            time.sleep(.6)
            status=200
        if self.headers.get("Authorization")!="Bearer "+self.server.key:
            status=401
        if status==200:
            text = json.dumps(content,ensure_ascii=False)
            if self.path.endswith("responses"):
                content = dict(output=[dict(content=[dict(type="output_text",text=text)])])
            else:
                message = dict(content=text)
                if data.get("tools"):
                    message = dict(tool_calls=[dict(function=dict(name="propose",arguments=text))])
                content = dict(choices=[dict(message=message)])
        self.send_response(status)
        self.end_headers()
        try:
            self.wfile.write(json.dumps(content).encode())
        except OSError:
            pass


class PilotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        worker.STORE = self.root/"store"
        worker.SETTINGS = worker.STORE/"projects.json"
        self.server = ThreadingHTTPServer(("127.0.0.1",0),Handler)
        self.server.requests = []
        self.server.replies = []
        self.server.key = uuid.uuid4().hex
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.address = "http://127.0.0.1:"+str(self.server.server_port)
        self.events = []
        worker.emit = lambda kind,**payload:self.events.append((kind,payload))
        self.app = worker.Session()
        self.config = dict(address=self.address,key=self.server.key,model="local-test")
        self.app.service.configure(self.config)
        self.project = find_project(Path("../KeyMini"))

    def command(self, action, failure=False, **args):
        self.events.clear()
        self.app.handle(dict(action=action,token=getattr(self.app.workspace,"token",None),**args))
        errors = [event["text"] for kind,event in self.events if kind=="aiError"]
        self.assertEqual(bool(errors),failure,errors)
        self.assertNotIn(self.server.key,json.dumps(self.events))

    def start(self):
        self.app.open(self.project)
        self.command("aiStart",snapshot=self.app.inputs.all_key)
        self.assertEqual(len(self.server.requests),0)
        return self.app.workspace

    def test_lan_http(self):
        for host in ("localhost","127.0.0.1","[::1]","10.0.0.1","10.255.255.254",
                     "172.16.0.1","172.31.255.254","192.168.1.100","[fd12::10]"):
            with self.subTest(host=host):
                base = "http://"+host+":11434"
                self.assertEqual(endpoint(base),base+"/v1/chat/completions")
                self.assertEqual(endpoint(base+"/v1/"),base+"/v1/chat/completions")
                self.assertEqual(endpoint(base+"/v1/responses"),base+"/v1/responses")
        for host in ("0.0.0.0","8.8.8.8","172.15.255.255","172.32.0.1","192.169.1.1",
                     "169.254.169.254","192.168.1.1.example.org","10.0.0.1@192.168.0.1",
                     "[2001:db8::1]","[::]","192.168.1.1/v1?key=secret","10.0.0.1/#test"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                endpoint("http://"+host)
        api = self.app.service
        base = "http://192.168.1.100:11434/v1"
        with self.assertRaises(ValueError):
            api.configure(dict(self.config,address=base,key=""))
        api.configure(dict(self.config,address=base))
        self.assertEqual(Service(worker.STORE).public()["address"],base+"/chat/completions")
        self.server.replies.append((200,dict(summary="OK")))
        with patch("socket.create_connection",return_value=socket.create_connection(self.server.server_address)) as connect:
            self.command("aiTest")
            self.assertEqual(connect.call_args.args[0],("192.168.1.100",11434))
        self.assertEqual(len(self.server.requests),1)

    def test_transport(self):
        api = Service(worker.STORE)
        self.assertNotIn(self.server.key,api.file.read_text())
        for url in ("http://example.org","https://user:pw@example.org","https://example.org?key=abc"):
            with self.assertRaises(ValueError):
                endpoint(url)
        with self.assertRaises(ValueError):
            api.configure(dict(self.config,address=self.address+"/other",key=""))
        self.server.replies.extend([(400,"response_format unsupported"),(200,dict(summary="OK"))])
        self.command("aiTest")
        self.assertNotIn("response_format",self.server.requests[-1])
        self.assertNotIn("KeyMini",str(self.server.requests))
        for code in (401,429,404,302):
            self.server.replies.append((code,self.server.key))
            with self.assertRaisesRegex(ValueError,str(code)):
                api.ask("JSON","test",lambda:None)
        self.server.replies.append(("slow",dict(summary="late")))
        with self.assertRaisesRegex(ValueError,"超时"):
            api.ask("JSON","test",lambda:None,timeout=.1)
        for mode,address in [("tool",self.address),("text",self.address+"/v1/responses")]:
            api.configure(dict(self.config,mode=mode,address=address))
            self.server.replies.append((200,dict(summary="OK")))
            self.assertEqual(api.ask("JSON","test",lambda:None)[0]["summary"],"OK")

    def test_guard(self):
        space = self.start()
        skill = self.app.skills.list()[0]
        self.app.skills.update("analyze",False,skill["body"])
        self.command("aiRun",True,task="analyze")
        self.assertFalse(self.server.requests)
        self.command("aiLock",locks=["wall"])
        for patch in (dict(wall=4),dict(stand=-20),dict(confirmed=["J1"]),dict(unknown=True)):
            self.server.replies.append((200,dict(summary="注入",patch=patch)))
            self.command("aiRun",True,task="shell")
        self.server.replies.append(("slow",dict(summary="迟到",patch={})))
        threading.Timer(.12,self.app.cancel.set).start()
        self.command("aiRun",True,task="board")
        self.app.cancel.clear()
        time.sleep(.65)
        self.assertEqual(space.state["history"],[])
        self.assertNotIn(self.server.key,str(self.server.requests))

    def test_workflow(self):
        space = self.start()
        self.assertEqual(set(space.catalog),{"J1","R1","C1","SW1"})
        self.assertEqual(len(space.data["board"]["holes"]),4)
        self.server.replies.extend([(200,dict(summary="检查缺模")),(200,dict(summary="沿用主板",patch={})),
                                    (200,dict(summary="保留按键",patch=dict(nuts=True,vents=3))),
                                    (200,dict(summary="降低上盖",patch=dict(top=0))),
                                    (200,dict(summary="预览",changes=[dict(kind="component",ref="J1",dx=1,dy=0)]))])
        self.command("aiRun",task="analyze")
        self.assertFalse(space.candidate)
        self.command("aiRun",task="board")
        board = space.load(space.candidate)
        self.assertEqual(board["evidence"]["J1"]["pins"],3)
        self.assertAlmostEqual(board["evidence"]["J1"]["size"][1],7.62,places=2)
        self.command("aiAccept")
        self.command("aiRun",task="shell",text="三处散热孔")
        shell = space.load(space.candidate)
        self.assertEqual(shell["parent"],board["id"])
        self.assertIn("key_SW1",shell["report"]["byLabel"])
        self.assertTrue(shell["report"]["motions"],shell["report"])
        self.assertEqual(shell["report"]["alternatives"][0]["state"],"blocked")
        self.command("aiRun",task="shell",text="降低上盖3 mm")
        lowered = space.load(space.candidate)
        self.assertEqual(list(lowered["changes"]),["top"])
        self.command("aiChoose",id="")
        self.assertEqual(space.state["current"],board["id"])
        self.command("aiChoose",id=shell["id"])
        self.command("aiAccept")
        self.command("aiRun",task="pcb")
        self.assertEqual(len(space.proposal["affectedNets"]),3)
        self.command("aiApply",mode="route",confirmed=True,path=str(self.root/"副本"))
        self.assertEqual(space.copy["reconnected"],3)
        self.assertIn("report",space.copy,space.copy.get("warnings"))
        destination = self.root/"test.zip"
        self.command("aiExport",path=str(destination))
        with ZipFile(destination) as archive:
            self.assertIn("Assembly.step",archive.namelist())
            self.assertFalse(json.loads(archive.read("仅供评审.json"))["release"])
            for name in archive.namelist():
                self.assertNotIn(self.server.key.encode(),archive.read(name))
        self.app.open(self.project)
        self.command("aiStart",snapshot=self.app.inputs.all_key)
        self.assertEqual(self.app.workspace.state["current"],shell["id"])
        self.assertEqual(len(self.server.requests),5)

    def test_rotated_board(self):
        shutil.copytree(self.project.parent,self.root/"custom",ignore=shutil.ignore_patterns("reports","*.step"))
        self.project = find_project(self.root/"custom")
        profile = read(self.project)
        next(iter(profile["profile"]["pcbs"].values()))["title"]="Control"
        self.project.write_text(json.dumps(profile),encoding="utf8")
        file = next((self.project.parent/"pcb").glob("*.epcb2"))
        lines = file.read_text(encoding="utf-8-sig").splitlines()
        for index,line in enumerate(lines):
            if line.startswith('{"type":"COMPONENT"') and "HDR" in line:
                lines[index]=line.replace('"angle":0,','"angle":90,')
        file.write_text("\n".join(lines),encoding="utf8")
        space = self.start()
        self.assertEqual(space.data["board"]["name"],"Control")
        self.command("aiManual",patch={},full=False)
        evidence=space.load(space.candidate)["evidence"]["J1"]
        self.assertAlmostEqual(evidence["size"][0],7.62,places=2)
        self.assertTrue(evidence["review"])
        self.project.write_text(json.dumps(profile,indent=2),encoding="utf8")
        self.command("aiAccept",True)
        self.assertFalse(space.state["current"])

    def test_missing_part_and_replacement(self):
        project = find_project(Path("../AssemblyPilot-R03"))
        self.app.open(project,"D1")
        self.command("aiStart",snapshot=self.app.inputs.all_key)
        space = self.app.workspace
        self.command("aiManual",patch={},full=False)
        board = space.load(space.candidate)
        self.assertEqual(board["evidence"]["J1"]["pins"],10)
        self.assertTrue(board["evidence"]["J1"]["review"])
        self.assertIn("估算",board["evidence"]["J1"]["source"])
        from build123d import Box, export_step
        part = self.root/"J1.step"
        export_step(Box(2.65,26.1,8.5),part)
        self.command("aiReplace",ref="J1",path=str(part))
        new = space.load(space.candidate)
        self.assertEqual(new["evidence"]["J1"]["size"],[2.65,26.1,8.5])
        self.assertTrue(new["evidence"]["J1"]["review"])
        self.assertEqual(new["evidence"]["R1"],board["evidence"]["R1"])
        self.assertEqual(new["parent"],board["id"])

    def test_rounded_outline(self):
        import math
        import ezdxf
        from build123d import import_step
        from assist import write_reference
        from eda import read_design
        from pcb_change import preview
        from board_model import estimate
        from pilot_cad import default_openings

        shutil.copytree(self.project.parent,self.root/"rounded")
        self.project = find_project(self.root/"rounded")
        file = next((self.project.parent/"pcb").glob("*.epcb2"))
        lines = file.read_text(encoding="utf-8-sig").splitlines()
        index = next(index for index,line in enumerate(lines)
                     if line.startswith('{"type":"POLY"') and '"layerId":11,' in line)
        header, raw = lines[index].removesuffix("|").split("||")
        body = json.loads(raw)

        def set_outline(angle, radius):
            body["path"] = ["R", -100, 1300, 2200, 1400, angle, radius]
            lines[index] = header+"||"+json.dumps(body)+"|"
            file.write_text("\n".join(lines),encoding="utf8")

        for angle,radius in [(20,100),(0,-1),(0,701)]:
            set_outline(angle,radius)
            with self.assertRaises(ValueError):
                read_design(self.project)
        set_outline(0,100)
        space = self.start()
        board = space.data["board"]
        self.assertAlmostEqual(board["cornerRadius"],2.54)
        self.assertAlmostEqual(board["outline"][2][1],-2.54)
        self.assertTrue(preview(self.project,[dict(kind="component",ref="J1",dx=1,dy=0)])["issues"])
        groups,_,_,_ = geometry(space.data,space.initial,False,{})
        plate = next(iter(groups["board"].values()))
        area = math.prod(board["size"])-(4-math.pi)*2.54**2
        area -= sum(math.pi*(hole["diameter"]/2)**2 for hole in board["holes"])
        self.assertAlmostEqual(plate.volume,area*board["thickness"],places=4)
        with ZipFile(self.root/"reference.zip","w") as archive:
            write_reference(archive,self.app.data)
        with ZipFile(self.root/"reference.zip") as archive:
            drawing = ezdxf.readfile(archive.extract("结构参考/板框与孔位.dxf",self.root))
            edge = drawing.modelspace().query('LWPOLYLINE[layer=="PCB"]').first
            self.assertEqual(sum(segment.dxftype()=="ARC" for segment in edge.virtual_entities()),4)
            model = import_step(archive.extract("结构参考/简化板卡.step",self.root))
            self.assertAlmostEqual(model.volume,plate.volume,places=4)
        self.assertEqual(estimate("C1",dict(footprint="C0402"))[:2],[1,.5])
        self.assertEqual(estimate("LED2",dict(footprint="LED-SMD_L1.0-W0.5_FC"))[:2],[1,.5])
        self.assertEqual(estimate("U1",dict(footprint="LQFP-48_L7.0-W7.0-H1.4-LS9.0")),[7,7,1.4])
        components = {f"LED{index}":dict(layer=1) for index in range(17)}
        self.assertFalse(default_openings(dict(board=dict(components=components))))
        self.assertEqual(default_openings(dict(board=dict(components={"LED1":dict(layer=1),"LED2":dict(layer=2)}))),
                         {"LED1":dict(face="top",type="light")})

    def test_side_port(self):
        space = self.start()
        params = merge(space.data,space.initial,dict(openings={"J1":dict(face="left")}))
        groups,_,_,tools = geometry(space.data,params,True,{})
        result = verify(groups,tools,params["order"],params["driver"])
        self.assertTrue(any(issue["moving"]=="Plug_J1" and issue["state"]=="blocked" for issue in result["issues"]))
        self.assertFalse(result["motions"])
        invalid = merge(space.data,params,dict(openings={"J1":dict(face="left",dx=300)}))
        with self.assertRaisesRegex(ValueError,"开孔位置"):
            geometry(space.data,invalid,True,{})

    def test_native(self):
        inputs = worker.Inputs(self.project,{},worker.STORE)
        data = prepare(inputs,inputs.data())
        data["paths"]["pcba"] = str(inputs.capture/"eda.step")
        data["hashes"]["pcba"] = data["hashes"]["native"]
        self.assertIn("PCB",real_parts(data)[0])

    def test_optimization(self):
        space = self.start()
        self.command("aiManual",patch=dict(top=-1),full=True)
        self.assertGreater(space.load(space.candidate)["blocked"],0)
        self.server.replies.extend([(200,dict(summary="抬高",patch=dict(top=-.5))),
                                    (200,dict(summary="恢复间距",patch=dict(top=3)))])
        self.command("aiRun",task="optimize")
        self.assertEqual(space.load(space.candidate)["blocked"],0)
        self.assertEqual(len(self.server.requests),2)
        self.assertFalse(space.state["current"])


if __name__=="__main__":
    unittest.main(verbosity=2)
