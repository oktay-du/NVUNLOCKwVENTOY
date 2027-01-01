import pathlib, unittest
R=(pathlib.Path(__file__).resolve().parents[1] / "src")
class Pwsh7(unittest.TestCase):
 def test_pwsh_preferred_powershell_only_fallback(self):
  # Not a hard one 'pwsh'-More appeals: shared pwsh_exe() with 5.1 fallback.
  for p in R.glob('*.py'):
   if p.name.startswith('test_'): continue
   t=p.read_text(encoding='utf-8')
   self.assertNotIn("['pwsh'",t,p.name)
   self.assertNotIn('["pwsh"',t,p.name)
   self.assertNotIn("['pwsh.exe'",t,p.name)
  self.assertIn("shutil.which('pwsh')",(R/'catalog.py').read_text(encoding='utf-8'))
  self.assertIn("'powershell.exe'",(R/'catalog.py').read_text(encoding='utf-8'))
 def test_guard_in_main_scripts(self):
  for n in ['Start.ps1','Install-SettingsUI.ps1','Create-USB.ps1','Apply-RegistryMods.ps1','Fix-Check.ps1','Build-WinPE.ps1','Studio-Config.ps1','Repair-USB.ps1','build-exe.ps1']:
   t=(R/n).read_text(encoding='utf-8'); self.assertIn('PSVersion.Major -lt 7',t,n); self.assertIn('pwsh',t,n)
   self.assertNotIn('5.1 is not used',t,n)
   self.assertIn('WARNING: PowerShell 7 (pwsh) not found',t,n)
 def test_create_usb_requires_admin_and_resolved_shell(self):
  script=(R/'Create-USB.ps1').read_text(encoding='utf-8')
  self.assertIn("if(-not $admin){throw",script)
  self.assertIn('& $script:PwshExe -NoProfile',script)
if __name__=='__main__': unittest.main()
