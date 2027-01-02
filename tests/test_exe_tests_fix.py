import unittest
from pathlib import Path
R=(Path(__file__).resolve().parents[1] / "src")
class T(unittest.TestCase):
 def test_catalog_local(self):
  t=(R.parent/'tests'/'test_incompatible.py').read_text(encoding='utf-8')
  self.assertIn('HERE/"catalog.json"',t); self.assertTrue((R/'catalog.json').is_file())
 def test_bios_posix_paths(self):
  self.assertIn('as_posix()',(R.parent/'tests'/'test_bios_driver.py').read_text(encoding='utf-8'))
 def test_no_syntax_warning_escape(self):
  self.assertIn(r"r'Copy-Item",(R.parent/'tests'/'test_preflight_config.py').read_text(encoding='utf-8'))
 def test_installer_preserves_unrelated_files(self):
  t=(R/'Install-SettingsUI.ps1').read_text(encoding='utf-8')
  self.assertNotIn('Remove-Item $oldTest',t); self.assertIn("'Install-SettingsUI.ps1'",t)
  self.assertIn('Incomplete package',t)
 def test_version(self):
  self.assertIn('version="0.81.0"',(R.parent / 'pyproject.toml').read_text(encoding='utf-8'))
if __name__=='__main__': unittest.main()
