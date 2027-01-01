"""Synthetic Linux media fixtures. No device enumeration, network or hardware access."""

import contextlib
from copy import deepcopy
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
import debian_usb as usb


def layout(p1, p3):
    children = []
    for i, (label, fs, mount) in enumerate(
        [("Ventoy", "exfat", p1), ("VTOYEFI", "vfat", None), ("NVUNLOCK", "vfat", p3)], 1
    ):
        children.append(
            {
                "type": "part",
                "kname": "sda" + str(i),
                "maj:min": f"8:{i}",
                "mountpoints": [mount],
                "label": label,
                "ro": False,
                "fstype": fs,
                "fsver": "FAT32",
                "partuuid": f"f1b68ab3-26d2-4267-9751-b455ca41120{i}",
            }
        )
    return [
        {
            "type": "disk",
            "kname": "sda",
            "tran": "usb",
            "serial": "SYNTHETIC",
            "rm": True,
            "ro": False,
            "pttype": "gpt",
            "children": children,
            "mountpoints": [None],
        }
    ]


class Layout(unittest.TestCase):
    def test_block_identity(self):
        rows = layout("/media/Ventoy", "/media/NVUNLOCK")
        self.assertEqual(usb.select_disk(rows, "/media/NVUNLOCK")["p3"], "8:3")
        for node, key, value in [
            (0, "ro", True),
            (0, "tran", "sata"),
            (0, "rm", False),
            (0, "pttype", "dos"),
            (1, "mountpoints", ["/"]),
            (2, "label", "unexpected"),
            (3, "ro", True),
            (3, "fstype", "ext4"),
            (3, "mountpoints", ["/media/NVUNLOCK", "/mnt/x"]),
        ]:
            copy = deepcopy(rows)
            item = copy[0] if not node else copy[0]["children"][node - 1]
            item[key] = value
            with self.assertRaises(ValueError):
                usb.select_disk(copy, "/media/NVUNLOCK")
        with self.assertRaises(ValueError):
            usb.select_disk(rows * 2, "/media/NVUNLOCK")

    def test_refuse_headless_approval(self):
        with patch("builtins.open", side_effect=OSError("no tty")):
            with self.assertRaisesRegex(ValueError, "terminal"):
                usb.approve({"partuuid": "synthetic"})

    def test_archive_and_content_pins(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr(usb.rc.DIRECT, b"fixture")
        with self.assertRaises(ValueError):
            usb.extract_loader(b.getvalue())
        with patch.object(usb.rc, "ZIP_SHA", usb.rc.sha(b.getvalue())):
            with self.assertRaises(ValueError):
                usb.extract_loader(b.getvalue())
            with patch.object(usb.rc, "EFI_SHA", usb.rc.sha(b"fixture")):
                self.assertEqual(usb.extract_loader(b.getvalue()), b"fixture")


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux dir_fd tests")
class Media(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        home = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.p1, self.p3 = home / "Ventoy", home / "NVUNLOCK"
        self.mount = str(self.p3)
        self.loader = self.p3 / usb.rc.VENTOY
        self.loader.parent.mkdir(parents=True)
        self.loader.write_bytes(b"old")
        self.ini = self.p3 / "tx.ini"
        self.ini.write_text("chain_target = " + usb.rc.WINDOWS + "\n")
        for name in ("fwimage", "fwsignature", "booter_load", "gsp_boot", "gsp_boot_desc"):
            (self.p3 / f"{name}_tu10x.bin").write_bytes(b"existing")
        (self.p1 / "ventoy").mkdir(parents=True)
        (self.p1 / "ventoy/ventoy_grub.cfg").write_text(
            usb.MARK + "chainloader ($vtoydev,3)/" + usb.rc.VENTOY
        )
        stack.enter_context(patch.object(usb, "MOUNTS", (str(home) + "/",)))
        self.disk = usb.select_disk(layout(str(self.p1), self.mount), self.mount)

        def dev(path):
            if path.is_relative_to(self.p3):
                return "8:3"
            if path.is_relative_to(self.p1):
                return "8:1"
            return "0:1"

        for helper in [
            patch.object(Path, "home", return_value=home),
            patch.object(usb, "inventory", return_value=self.disk),
            patch.object(usb, "number", side_effect=dev),
            patch.object(Path, "is_mount", return_value=True),
            patch.object(usb.rc, "EFI_SHA", usb.rc.sha(b"new")),
            patch.object(usb.rc, "LEGACY", {usb.rc.sha(b"old"): "previous"}),
        ]:
            stack.enter_context(helper)
        self.consent = stack.enter_context(patch.object(usb, "approve"))
        self.download = stack.enter_context(patch.object(usb, "fetch", return_value=b"new"))

    def test_audit_and_update(self):
        original = self.ini.read_bytes()
        self.assertTrue(usb.run("audit", self.mount)["change"])
        self.consent.assert_not_called()
        self.download.assert_not_called()
        result = usb.run("update", self.mount)
        self.assertTrue(result["updated"])
        self.assertEqual(Path(result["backup"]).read_bytes(), b"old")
        self.assertEqual(self.loader.read_bytes(), b"new")
        self.assertEqual(self.ini.read_bytes(), original)
        self.assertFalse(usb.run("update", self.mount)["change"])
        self.download.assert_called_once()
        self.consent.assert_called_once()

    def test_refuse_redirected_loader(self):
        old = self.loader.rename(self.loader.with_name("old"))
        self.loader.symlink_to(old)
        with self.assertRaises(ValueError):
            usb.run("update", self.mount)
        self.consent.assert_not_called()

    def test_refuse_unknown_loader(self):
        self.loader.write_bytes(b"other")
        with self.assertRaises(ValueError):
            usb.run("update", self.mount)
        self.download.assert_not_called()

    def test_reject_boot_loop(self):
        self.ini.write_text(
            self.ini.read_text() + "chain_target_disk = " + self.disk["partuuid"] + "\n"
        )
        with self.assertRaises(ValueError):
            usb.run("update", self.mount)
        self.consent.assert_not_called()

    def test_mcp_update(self):
        with (
            patch.object(usb.server, "TOOLS", list(usb.server.TOOLS)),
            patch.object(usb.server, "BY_NAME", dict(usb.server.BY_NAME)),
            patch.object(usb.server, "call", usb.server.call),
        ):
            usb.register()
            with self.assertRaises(ValueError):
                usb.server.call("usb_update", {"mount": self.mount, "force": True})
            self.assertTrue(usb.server.call("usb_audit", {"mount": self.mount})["change"])
            out = usb.server.call("usb_update", {"mount": self.mount})
            self.assertTrue(out["updated"])
            self.consent.assert_called_once()

    def test_cancel(self):
        self.consent.side_effect = ValueError("cancel")
        with self.assertRaises(ValueError):
            usb.run("update", self.mount)
        self.download.assert_not_called()
        self.assertEqual(self.loader.read_bytes(), b"old")

    def test_recheck_disk(self):
        self.consent.side_effect = lambda plan: self.disk.update(serial="changed")
        with self.assertRaises(ValueError):
            usb.run("update", self.mount)
        self.assertEqual(self.loader.read_bytes(), b"old")

    def test_failed_commit_leaves_original(self):
        with patch.object(usb.os, "replace", side_effect=OSError("device removed")):
            with self.assertRaisesRegex(RuntimeError, "Original saved"):
                usb.run("update", self.mount)
        self.assertEqual(list(self.loader.parent.iterdir()), [self.loader])
        self.assertEqual(self.loader.read_bytes(), b"old")


if __name__ == "__main__":
    unittest.main()
