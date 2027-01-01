import hashlib,json,pathlib,tempfile,unittest
B=(pathlib.Path(__file__).resolve().parents[1] / "src")
import sys;sys.path.insert(0,str(B))
from verify_usb import verify_usb
def build(root):
    base=root/'P1';nv=root/'NV'
    for rel in ('ventoy/ventoy.json','ventoy/ventoy_grub.cfg','Profiles/selection.json',
                'Profiles/Standard.json','GPU-Tools/session.json','Start.txt','tx.ini',
                'ssdiag.exe','EFI/NVUNLOCK2/BOOTX64.EFI','tx-ada.bin',
                'Scripts/Windows/FirstBoot-Windows.ps1','BIOS-Library/x.rom'):
        p=base/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'x'*10)
    for rel in ('EFI/NVUNLOCK/BOOTX64.EFI','tx.ini','ssdiag.exe','tx-ada.bin'):
        p=nv/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'x'*10)
    man=base/'BIOS-Tools'/'manifest.json';man.parent.mkdir(parents=True,exist_ok=True)
    man.write_text(json.dumps([{'path':'BIOS-Library/x.rom','sha256':hashlib.sha256(b'x' * 10).hexdigest()}]))
    (nv/"tx.ini").write_text(r"chain_target = \EFI\Microsoft\Boot\bootmgfw.efi")
    (base/"ventoy/ventoy_grub.cfg").write_text("chainloader ($vtoydev,3)/EFI/NVUNLOCK/BOOTX64.EFI")
    return base,nv
class T(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        import rc7_assets as rc
        stub=rc.sha(b"x"*10)
        self.enterContext(patch.multiple(rc,EFI_SHA=stub,DIAG_SHA=stub))
    def test_all_present_ok(self):
        with tempfile.TemporaryDirectory() as d:
            base,nv=build(pathlib.Path(d))
            ok,lines=verify_usb(base,nv_root=nv,bins=['tx-ada.bin'],profile_name='Standard',
                scripts=[str(base/'Scripts/Windows/FirstBoot-Windows.ps1')],
                copied=[base/'BIOS-Library/x.rom'])
            self.assertTrue(ok,'\n'.join(lines))
            self.assertIn('ALL FILES PRESENT',lines[0])
    def test_modified_firmware_blocks_eject(self):
        with tempfile.TemporaryDirectory() as d:
            base,nv=build(pathlib.Path(d))
            (base / 'BIOS-Library/x.rom').write_bytes(b'y' * 10)
            ok,lines=verify_usb(base,nv_root=nv)
            self.assertFalse(ok)
            self.assertIn('SHA256 mismatch', '\n'.join(lines))

    def test_missing_blocks_eject(self):
        with tempfile.TemporaryDirectory() as d:
            base,nv=build(pathlib.Path(d));(nv/'EFI/NVUNLOCK/BOOTX64.EFI').unlink()
            ok,lines=verify_usb(base,nv_root=nv,bins=['tx-ada.bin'],profile_name='Standard',copied=[])
            self.assertFalse(ok);self.assertIn('DO NOT EJECT',lines[0])
    def test_empty_file_counts_missing(self):
        with tempfile.TemporaryDirectory() as d:
            base,nv=build(pathlib.Path(d));(nv/'tx.ini').write_bytes(b'')
            ok,_=verify_usb(base,nv_root=nv,bins=['tx-ada.bin'],copied=[])
            self.assertFalse(ok)
    def test_eject_only_after_verify_in_studio(self):
        s=(B/'Studio.py').read_text(encoding='utf-8')
        self.assertLess(s.index('copy_library_to_usb'),s.index('verify_usb(base'))
        self.assertLess(s.index('verify_usb(base'),s.index('Eject the drive now'))
        self.assertIn('File check failed',s)
        self.assertIn('All files verified',s)
if __name__=='__main__':unittest.main()
