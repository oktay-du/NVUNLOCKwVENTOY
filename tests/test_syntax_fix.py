import py_compile, unittest
from pathlib import Path
class SyntaxFix(unittest.TestCase):
    def test_all_python_files_compile(self):
        files=sorted((Path(__file__).resolve().parents[1] / "src").glob("*.py"))
        self.assertGreater(len(files),40)
        for f in files: py_compile.compile(str(f), doraise=True)
    def test_gpc_preview_uses_snapshot(self):
        s=((Path(__file__).resolve().parents[1] / "src")/"Studio.py").read_text(encoding="utf-8")
        self.assertIn("\n            preview+='\\n'+gpu_config.render(_dcfg_save)", s)
if __name__=="__main__": unittest.main()
