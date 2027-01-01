"""0.67.0: GPU-Config line 4060 instead 2080 + tx.ini-Check.

Bug (NVUNLOCKwVENTOY, 2080-Stick): GPU-Config 1E90 tu10x
gpc/tpc/rebar, below after writing GPU-Config 28A0 ad102 and
File check only checked 'quadro = true'.  Cause: save() Called for
Create-USB rescan() on, rescan() Called the Reset() and invited the local
MSI-RTX-4060; tx.ini It was then used with Device=4060 Written (Without
gpc/tpc/rebar) Then the checker also counted on the 4060.
"""
import json
import tempfile
import unittest
from pathlib import Path

import gpu_config
from verify_usb import verify_usb

ROOT = (Path(__file__).resolve().parents[1] / "src")
CFG2080 = gpu_config.resolve(dev="1E90", sub="131F1043",
                             name="RTX 2080 Max-Q")
CFG4060 = gpu_config.resolve(dev="28A0", sub="13B91462",
                             name="RTX 4060 Laptop GPU")
TX2080 = ("chain_target = x\ngpc_unlock = all-off\n"
          "tpc_unlock = all-off\nquadro = true\nrebar = auto\n"
          "rebar_realloc = best-effort\n")
TX4060 = "chain_target = x\nquadro = true\n"


def make_stick(tx_pass1, tx_pass2):
    tmp = tempfile.TemporaryDirectory()
    base = Path(tmp.name) / "P1"
    nv = Path(tmp.name) / "NVUNLOCK"
    for rel in ("ventoy/ventoy.json", "ventoy/ventoy_grub.cfg",
                "Profiles/selection.json", "GPU-Tools/session.json",
                "Start.txt", "EFI/NVUNLOCK2/BOOTX64.EFI",
                "ssdiag.exe", "fwimage_tu10x.bin"):
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")
    (base / "BIOS-Tools").mkdir(parents=True, exist_ok=True)
    (base / "BIOS-Tools" / "manifest.json").write_text("[]")
    (base / "tx.ini").write_text(tx_pass2)
    (nv / "EFI" / "NVUNLOCK").mkdir(parents=True, exist_ok=True)
    (nv / "EFI" / "NVUNLOCK" / "BOOTX64.EFI").write_bytes(b"x")
    (nv / "ssdiag.exe").write_bytes(b"x")
    (nv / "fwimage_tu10x.bin").write_bytes(b"x")
    import rc7_assets as rc
    (base/"ventoy/ventoy_grub.cfg").write_text("chainloader ($vtoydev,3)/"+rc.VENTOY)
    (nv / "tx.ini").write_text(tx_pass1.replace("chain_target = x","chain_target = "+rc.WINDOWS))
    return tmp, base, nv


class TxExpectForbid(unittest.TestCase):
    def test_2080_expect_gpc_tpc_rebar_quadro(self):
        exp = gpu_config.tx_expect(CFG2080, {})
        for line in ("gpc_unlock = all-off", "tpc_unlock = all-off",
                     "rebar = auto", "rebar_realloc = best-effort",
                     "quadro = true"):
            self.assertIn(line, exp)
        self.assertEqual(gpu_config.tx_forbid(CFG2080), ())

    def test_4060_expect_quadro_only_forbid_turing_keys(self):
        self.assertEqual(gpu_config.tx_expect(CFG4060, {}),
                         ("quadro = true",))
        self.assertEqual(gpu_config.tx_forbid(CFG4060),
                         ("gpc_unlock", "tpc_unlock", "rebar",
                          "rebar_realloc"))

    def test_render_names_exact_device(self):
        self.assertIn("GPU-Config 1E90/131F1043",
                      gpu_config.render(CFG2080))
        self.assertIn("gpc_unlock=all-off",
                      gpu_config.render(CFG2080))


class VerifyTxContent(unittest.TestCase):
    def run_verify(self, tx1, tx2, cfg):
        tmp, base, nv = make_stick(tx1, tx2)
        self.addCleanup(tmp.cleanup)
        from unittest.mock import patch
        import rc7_assets as rc
        self.enterContext(patch.multiple(rc,EFI_SHA=rc.sha(b"x"),DIAG_SHA=rc.sha(b"x")))
        return verify_usb(base, nv_root=nv,
                          bins=["fwimage_tu10x.bin"],
                          tx_expect=gpu_config.tx_expect(cfg, {}),
                          tx_forbid=gpu_config.tx_forbid(cfg))

    def test_2080_full_tx_passes(self):
        ok, lines = self.run_verify(TX2080, TX2080, CFG2080)
        self.assertTrue(ok, lines)
        self.assertTrue(any("gpc_unlock = all-off" in ln
                            and "rebar = auto" in ln for ln in lines))

    def test_2080_quadro_only_tx_fails(self):
        # Exactly the bug: tx.ini as written for the 4060.
        ok, lines = self.run_verify(TX4060, TX4060, CFG2080)
        self.assertFalse(ok)
        self.assertTrue(any("missing" in ln and "gpc_unlock" in ln
                            for ln in lines))

    def test_4060_with_turing_keys_fails(self):
        ok, lines = self.run_verify(TX2080, TX2080, CFG4060)
        self.assertFalse(ok)
        self.assertTrue(any("Forbidden keys" in ln
                            for ln in lines))


class StudioSnapshot(unittest.TestCase):
    src = (ROOT / "Studio.py").read_text(encoding="utf-8")

    def test_rescan_keep_in_save(self):
        self.assertIn("def rescan(keep=False):", self.src)
        self.assertIn("rescan(keep=True)", self.src)

    def test_snapshot_used_for_tx_and_verify(self):
        self.assertIn("_dcfg_save=device_cfg()", self.src)
        self.assertIn("device=_dcfg_save", self.src)
        self.assertIn("gpu_config.render(_dcfg_save)", self.src)
        self.assertIn("gpu_config.tx_expect(_dcfg_save", self.src)
        self.assertIn("gpu_config.tx_forbid(_dcfg_save)", self.src)
        # After taking a snapshot, save() must not call device_cfg()
        # For tx.ini/Use of the check (Local GPU to rescan).
        tail = self.src.split("_dcfg_save=device_cfg()", 1)[1]
        tail = tail.split("def update():", 1)[0]
        self.assertNotIn("device=device_cfg()", tail)
        self.assertNotIn("tx_expect(device_cfg()", tail)


if __name__ == "__main__":
    unittest.main()
