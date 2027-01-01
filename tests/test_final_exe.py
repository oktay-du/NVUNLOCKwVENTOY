import pathlib, unittest
R=(pathlib.Path(__file__).resolve().parents[1] / "src")
class FinalExe(unittest.TestCase):
    def test_repair_no_format(self):
        s=(R/'Repair-USB.ps1').read_text(encoding='utf-8')
        for bad in ('Format-Volume','Clear-Disk','New-Partition','Remove-Partition'):
            self.assertNotIn(bad,s)
        for need in ('gpc_unlock = all-off','tpc_unlock = all-off','rebar = auto','tx.ini.bak','NVUNLOCK','ALL FILES PRESENT'):
            self.assertIn(need,s)
    def test_build_exe_isolated(self):
        s=(R/'build-exe.ps1').read_text(encoding='utf-8')
        self.assertIn('build-venv',s);self.assertIn('--add-data',s)
        self.assertIn('--uac-admin',s);self.assertIn('SHA256',s)
        self.assertNotIn('python -m pip install pyinstaller',s)
        for f in ('catalog.json','models.json','Create-USB.ps1','Repair-USB.ps1','Matrix','LaptopPerformancePlus'):
            self.assertIn(f,s)
    def test_frozen_paths(self):
        c=(R/'catalog.py').read_text(encoding='utf-8');s=(R/'Studio.py').read_text(encoding='utf-8')
        self.assertIn('_MEIPASS',c);self.assertIn('APP_DIR',c)
        self.assertIn("APP_DIR/'create-usb-result.json'",s)
        self.assertNotIn("ROOT/'create-usb-result.json'",s)
    def test_version_consistent(self):
        self.assertIn('version="0.78.8"',(R.parent / 'pyproject.toml').read_text(encoding='utf-8'))
        self.assertIn('Version: 0.78.8',(R.parent / 'build-linux.sh').read_text(encoding='utf-8'))
        self.assertIn('0.78.8',(R/'version-info.txt').read_text(encoding='utf-8'))
if __name__=='__main__':unittest.main()
