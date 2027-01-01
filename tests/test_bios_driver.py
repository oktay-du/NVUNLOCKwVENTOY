import tempfile, unittest
from pathlib import Path
import bios_driver as bd, settings_model as sm

class T(unittest.TestCase):
    def test_hardware_folder(self):
        self.assertEqual(bd.hardware_folder("RTX 2080 Ti"), "RTX-2080-Ti")
        self.assertEqual(bd.hardware_folder("RX 580"), "RX-580")
    def test_import_copy_all_gpus(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d); lib=d/"lib"; usb=d/"usb"
            for hw,kind in [("RTX 2080 Ti","Original"),("RTX 2080 Ti","Modded"),
                            ("RX 580","Original"),("RX 580","Firmware")]:
                src=d/f"{hw}-{kind}.rom"; src.write_bytes(b"bios"+kind.encode())
                bd.import_bios(src,hw,kind,lib)
            bd.generate_driver("RTX 4060","1.0",lib)
            copied=bd.copy_library_to_usb(usb,lib)
            paths={p.relative_to(usb).as_posix() for p in copied}
            self.assertTrue(any("RTX-2080-Ti/Modded" in p for p in paths))
            self.assertTrue(any("RX-580/Firmware" in p for p in paths))
            self.assertTrue(any("Driver-Mod/RTX-4060" in p for p in paths))
            self.assertTrue((usb/"BIOS-Tools/manifest.json").is_file())
            # Re-copies copied again (idempotent)
            self.assertEqual(len(bd.copy_library_to_usb(usb,lib)),len(copied))
    def test_flash_gate(self):
        with tempfile.TemporaryDirectory() as d:
            b=Path(d)/"o.rom"; m=Path(d)/"m.rom"; b.write_bytes(b"o")
            self.assertFalse(bd.flash_allowed(b,m,2))
            m.write_bytes(b"m")
            self.assertFalse(bd.flash_allowed(b,m,1))
            self.assertTrue(bd.flash_allowed(b,m,2))
    def test_commands(self):
        self.assertIn("nvflash64 --save",bd.bios_commands("NVIDIA","RTX 4060")["read"])
        self.assertIn("atiflash",bd.bios_commands("AMD","RX 580")["flash"])
    def test_driver_preset(self):
        p=bd.DRIVER_PRESET
        self.assertTrue(p["telemetry_off"] and p["nvidia_container"]
                        and p["msi_mode"] and p["hd_audio_keep_alive"])
        self.assertNotIn("custom_signing", p)  # No signature config
        self.assertFalse(p["nvenc_patch"])
    def test_decisions(self):
        self.assertEqual(bd.install_decision(True),"install_now")
        self.assertEqual(bd.install_decision(False),"usb_only")
        self.assertEqual(bd.copy_decision(True),"copy_now_and_on_rebuild")
        self.assertEqual(bd.copy_decision(False),"copy_on_rebuild")
    def test_overview(self):
        enabled=sm.defaults()["enabled"]
        o=bd.overview(enabled,sm.OPTIONS)
        self.assertTrue(any("unlocker" in x for x in o["windows_boot"]))
        self.assertTrue(o["windows_os"] and o["linux_os"])
        self.assertIn("Windows:",bd.overview_text(enabled,sm.OPTIONS))
        self.assertIn("Linux:",bd.overview_text(enabled,sm.OPTIONS))
    def test_taste9_badge_and_main_buttons(self):
        src=((Path(__file__).resolve().parents[1] / "src")/"Studio.py").read_text(encoding='utf-8')
        self.assertIn('make_toggle(rescue_row,"Key 9',src)
        for label in ("BIOS Mod","Creating NVIDIA Drivers","Mod overview"):
            self.assertIn(label,src)
        self.assertIn("copy_library_to_usb(base,progress=",src)
if __name__=="__main__": unittest.main()
