import pathlib,unittest
B=(pathlib.Path(__file__).resolve().parents[1] / "src")
class T(unittest.TestCase):
    def setUp(self): self.s=(B/'Create-USB.ps1').read_text(encoding='utf-8')
    def test_ssdiag_own_asset_download(self):
        self.assertIn('ssdiag-x86_64-windows-0.9.14.exe',self.s)
        self.assertIn('releases/download/v2.3.0-rc7/ssdiag-x86_64-windows-0.9.14.exe',self.s)
        self.assertIn('Invoke-WebRequest $ssUrl -OutFile $ssPath',self.s)
    def test_ssdiag_copied_both_passes(self):
        self.assertIn("foreach ($part in 1,3)",self.s)
        self.assertIn("Copy-NvVerified $ssPath $root 'ssdiag.exe' $part",self.s)
    def test_partition_order_checked(self):
        self.assertIn('Sort-Object Offset',self.s)
        self.assertIn("Partition order OK: P1 Data -> P2 VTOYEFI -> P3 NVUNLOCK FAT32",self.s)
        self.assertIn("Partitions Order Wrong",self.s)
if __name__=='__main__': unittest.main()
