"""Offline CI test suite: rebuilds every template and audits SimaticML/HMI/Tag consistency."""
import pathlib
import subprocess
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from plc_toolkit import checker, lad, hmi  # noqa: E402


class TestPlcTemplates(unittest.TestCase):
    def test_01_toolkit_primitives(self):
        u = lad.net(("and", "Start", "/Stop"), [("coil", "Run")])
        ob = lad.build_ob([(u, "01 Seal", "")])
        self.assertTrue(lad.validate(ob))
        tags_xml = hmi.build_tags([("Start", "Bool", "%M0.0"), ("Val", "Real", "%MD10")])
        self.assertTrue(hmi.validate_tags(tags_xml))

    def test_02_build_and_audit_all_templates(self):
        tpl_root = REPO_ROOT / "templates"
        tpl_dirs = sorted([d for d in tpl_root.iterdir() if d.is_dir() and (d / "build.py").exists()])
        self.assertGreaterEqual(len(tpl_dirs), 7)
        for td in tpl_dirs:
            with self.subTest(template=td.name):
                proc = subprocess.run([sys.executable, str(td / "build.py")], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, msg=f"{td.name} failed:\n{proc.stdout}\n{proc.stderr}")
                res = checker.audit_template_dist(td / "dist")
                self.assertEqual(res["status"], "PASS")

    def test_03_no_vm_paths_or_local_credentials(self):
        import re
        bad_suffix = {".log", ".vmx", ".vmdk", ".vmsd", ".nvram", ".ap15", ".ap16", ".ap17", ".ap18", ".ap19", ".exe", ".dll", ".pdb"}
        rules = [
            re.compile(r"[A-Za-z]:\\Users\\[^\\\s]+", re.I),
            re.compile(r"(?i)\b(?:guest_pass|password|passwd|api[_-]?key|secret|token)\b\s*[:=]\s*['\"]?(?!YOUR_|<)[^\s'\"]{4,}"),
        ]
        for p in REPO_ROOT.rglob("*"):
            if not p.is_file() or ".git" in p.parts:
                continue
            self.assertNotIn(p.suffix.lower(), bad_suffix, msg=f"local/binary artifact should not be published: {p}")
            if p.resolve() == pathlib.Path(__file__).resolve():
                continue
            text = p.read_text(encoding="utf-8-sig", errors="ignore")
            for rx in rules:
                self.assertIsNone(rx.search(text), msg=f"potential local/credential leak in {p}: {rx.pattern}")


if __name__ == "__main__":
    unittest.main()
