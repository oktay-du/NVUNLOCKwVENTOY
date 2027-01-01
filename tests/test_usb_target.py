"""USB tests use simulated layouts only, never a real disk."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fix_status
import settings_model
import usb_target

DISK = {
    "diskNumber": 4,
    "p1Letter": "G",
    "nvLetter": "K",
    "guid": "12345678-1234-4234-8234-123456789abc",
    "target": r"\EFI\BOOT\BOOTX64.EFI",
}


class UsbTarget(unittest.TestCase):
    def test_live_partition_binding(self):
        state = settings_model.defaults()
        usb_target.validate_target(DISK, 4, "G:\\", dict(DISK, bins=["tx-ada.bin"]))
        usb_target.bind_pass_one(state, DISK)
        first = settings_model.render_tx_ini("E", state, 1)
        second = settings_model.render_tx_ini("E", state, 2)
        self.assertIn("chain_target = " + DISK["target"], first)
        self.assertIn("chain_target_disk = " + DISK["guid"], first)
        self.assertNotIn(DISK["guid"], second)
        self.assertIn("bootmgfw.efi", second)

    def test_stale_result_rejected(self):
        for changes in ({"diskNumber": 1}, {"p1Letter": "D"}, {"nvLetter": "E"},
                        {"guid": "other"}, {"bins": ["../bad.bin"]}):
            old = dict(DISK, bins=["tx-ada.bin"])
            old.update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                usb_target.validate_target(DISK, 4, "G:\\", old)

    def test_bad_live_devices(self):
        for change in ({"nvLetter": "G"}, {"p1Letter": "D"}, {"target": "wrong.efi"},
                       {"guid": "0" * 32}, {"guid": "bad"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                usb_target.validate_target(dict(DISK, **change), 4, "G:\\")

    def test_diagnostic_verdict(self):
        for value in ("NOT_UNLOCKED", "NOT UNLOCKED", "LOCKED\nUNLOCKED"):
            self.assertIs(fix_status.parse_ssdiag(value)["unlock"], False)
        self.assertIsNone(fix_status.parse_ssdiag("UNLOCKED_EXAMPLE")["unlock"])

    def test_untrusted_diagnostic_never_runs(self):
        with tempfile.TemporaryDirectory() as folder, patch("fix_status.subprocess.run") as run:
            fake = Path(folder) / "ssdiag.exe"
            fake.write_bytes(b"invalid")
            self.assertIsNone(fix_status.run_ssdiag([fake])["unlock"])
            run.assert_not_called()

    @unittest.skipUnless(shutil.which("pwsh"), "PowerShell 7 required")
    def test_real_powershell_inventory_functions(self):
        script = (Path(__file__).resolve().parents[1] / "src" / "Test-MediaFixtures.ps1")
        result = subprocess.run(
            ["pwsh", "-NoProfile", "-NonInteractive", "-File", str(script)],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
