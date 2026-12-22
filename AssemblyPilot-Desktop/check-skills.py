import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP / "engine"))
from pilot_skills import SkillStore


class SkillTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix="AssemblyPilot-skills-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.store = SkillStore(self.root / "data")
        self.folder = self.root / "fixture"
        self.folder.mkdir()
        self.document = self.folder / "SKILL.md"
        self.document.write_text(
            "---\nname: clamp-check\ndescription: >-\n  核对夹具\n  夹紧方向\nlicense: MIT\n"
            "metadata:\n  author: '测试作者'\n  version: \"0.1\"\n---\n原始夹具规则\n", encoding="utf-8-sig")

    def test_builtin_contract(self):
        items = self.store.list()
        self.assertEqual([item["task"] for item in items],
                         ["analyze", "parts", "board", "shell", "assembly", "verify", "optimize", "pcb"])
        notices = (APP / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        for item in items:
            self.assertTrue(item["builtin"] and item["enabled"] and not item["modified"])
            self.assertEqual(item["task"], item["id"])
            self.assertRegex(item["source"], r"^https://github.com/.+/blob/[0-9a-f]{40}/")
            self.assertEqual(item["license"], "MIT")
            self.assertIn("Copyright (c) 2026", item["licenseText"])
            self.assertIn(item["licenseText"].strip(), notices)
            self.assertTrue(all(item[key] for key in ("name", "description", "author", "version", "notes")))
            prompt = self.store.prompt(item["task"], [])
            self.assertIn(item["body"], prompt)
            self.assertNotIn("MIT License", prompt)
            for other in items:
                if other != item:
                    self.assertNotIn(other["body"], prompt)
        self.assertIn("references/access.md", self.store.prompt("shell", []))
        self.assertNotIn("references/access.md", self.store.prompt("pcb", []))
        json.dumps(items, allow_nan=False)
        self.assertFalse(self.store.root.exists())

    def test_persistent_edit_disable_and_reset(self):
        initial = self.store.list()[0]
        self.store.update(id="analyze", enabled=False, body="仅测试副本")
        other = SkillStore(self.store.root)
        self.assertTrue(other.list()[0]["modified"])
        with self.assertRaisesRegex(ValueError, "禁用"):
            other.prompt("analyze", ["board"])
        self.assertNotIn("仅测试副本", other.prompt("board", ["analyze"]))
        self.assertEqual(SkillStore(self.root / "independent").list()[0], initial)
        other.update("analyze", True, "仅测试副本")
        self.assertIn("仅测试副本", self.store.prompt("analyze", []))
        self.assertEqual(self.store.reset("analyze"), initial)
        self.assertEqual(other.list()[0], initial)

    def test_import_is_snapshot_and_extra_only(self):
        (self.folder / "references").mkdir()
        (self.folder / "references/fixture.md").write_text("夹具专用参考", encoding="utf-8")
        (self.folder / "LICENSE").write_text("测试许可声明", encoding="utf-8")
        item = self.store.import_folder(self.folder)
        self.assertFalse(item["builtin"])
        self.assertEqual(item["author"], "测试作者")
        self.assertEqual(item["description"], "核对夹具 夹紧方向")
        self.assertEqual(item["version"], "0.1")
        self.assertEqual(item["licenseText"], "测试许可声明")
        with self.assertRaises(ValueError):
            self.store.import_folder(self.folder)
        self.document.unlink()
        (self.folder / "references/fixture.md").unlink()
        key = item["id"]
        self.assertNotIn("夹具专用参考", self.store.prompt("board", []))
        mixed = self.store.prompt("shell", [key, "shell", key, "pcb"])
        self.assertEqual(mixed.count("夹具专用参考"), 1)
        self.assertEqual(mixed.count("原始夹具规则"), 1)
        self.assertEqual(mixed.count("【参考 shell/references/access.md】"), 1)
        self.assertIn("【参考 pcb/references/recheck.md】", mixed)
        self.assertNotIn("测试许可声明", mixed)
        with self.assertRaises(ValueError):
            self.store.prompt(key, [])
        self.store.update(key, False, "改写")
        self.assertNotIn("夹具专用参考", self.store.prompt("analyze", [key]))
        self.assertEqual(self.store.reset(key), item)

    def test_reject_unsafe_identifiers_and_invalid_documents(self):
        for key in ("board", "../shell", r"..\shell", "C:/bad", "a:b", "a--b", "a" * 65):
            self.document.write_text(f"---\nname: {key}\ndescription: 示例\n---\n测试", encoding="utf-8")
            with self.assertRaises(ValueError):
                self.store.import_folder(self.folder)
        for key in ("../shell", "missing", "shell/..", None):
            with self.assertRaises(ValueError):
                self.store.update(key, True, "替换")
            with self.assertRaises(ValueError):
                self.store.reset(key)
            with self.assertRaises(ValueError):
                self.store.prompt("shell", [key])
        for content in ("测试", "---\nname: sample\n---\n缺描述", "---\nname: bad\nname: other\ndescription: x\n---\ny",
                        "---\nname: bad\ndescription: x\nallowed-tools: Bash\n---\ny", "过大" * 65536):
            self.document.write_text(content, encoding="utf-8")
            with self.assertRaises(ValueError):
                self.store.import_folder(self.folder)
        self.assertFalse(self.store.root.exists())

    def test_reject_scripts_and_escape(self):
        for relative in ("run.py", "references/a.JS", "references/setup.ps1", "references/file.cmd",
                         "references/bad.dll", "scripts/test.md"):
            path = self.folder / relative
            path.parent.mkdir(exist_ok=True)
            path.write_text("未授权内容", encoding="utf-8")
            with self.assertRaises(ValueError):
                self.store.import_folder(self.folder)
            path.unlink()
        for body in (" ", "[ref](../escape.md)", "[ref](file:///secret)", "[ref](%2e%2e/out)",
                     "<script>bad</script>", "```python\npass\n```", "\0", "a" * 65537):
            with self.assertRaises(ValueError):
                self.store.update("parts", True, body)
        with self.assertRaises(ValueError):
            self.store.update("parts", "false", "新正文")
        self.assertFalse(self.store.root.exists())

    def test_reject_linked_reference(self):
        original = self.root / "outside.md"
        original.write_text("目录外", encoding="utf-8")
        refs = self.folder / "references"
        refs.mkdir()
        alias = refs / "linked.md"
        alias.hardlink_to(original)
        with self.assertRaises(ValueError):
            self.store.import_folder(self.folder)
        alias.unlink()
        try:
            alias.symlink_to(original)
        except OSError:
            self.skipTest("当前系统不允许创建符号链接")
        with self.assertRaises(ValueError):
            self.store.import_folder(self.folder)

    def test_failed_save_preserves_last_state(self):
        self.store.update("board", True, "前一个版本")
        with patch("pilot_skills.os.replace", side_effect=OSError("写入失败")):
            with self.assertRaises(OSError):
                self.store.update("board", False, "不应生效")
        self.assertIn("前一个版本", self.store.prompt("board", []))
        self.assertEqual(list(self.store.root.iterdir()), [self.store.state])


if __name__ == "__main__":
    unittest.main(verbosity=2)
