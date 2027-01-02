"""Capacity and pre-write guards for small removable drives."""
import json
import unittest
from unittest.mock import patch

import fix_status
import headless_media as media
import partitions


class MinimalSetup(unittest.TestCase):
    def test_small_drive(self):
        size = 8011120640 / 1024**3
        for plan in (partitions.plan(size), fix_status.partition_plan(size)):
            self.assertEqual(plan["setup"], "minimal")
            self.assertEqual([p["label"] for p in plan["partitions"]], ["Ventoy", "VTOYEFI", "NVUNLOCK"])
            self.assertEqual(plan["partitions"][0]["gib"] * 1024, 8011120640 // 1024**2 - 550)
        self.assertEqual(partitions.plan(size, setup="standard")["system_estimate_gib"], 6)

    def test_capacity_boundaries(self):
        for setup, floor in (("minimal", 1062), ("standard", 6694)):
            partitions.plan(floor / 1024, setup=setup)
            with self.assertRaises(ValueError):
                partitions.plan(floor / 1024 - 1 / 1024**3, setup=setup)
        with self.assertRaises(ValueError):
            partitions.plan(8, {"enabled": True}, setup="minimal")
        with self.assertRaises(ValueError):
            partitions.plan(6757 / 1024, {"enabled": True})
        self.assertEqual(partitions.plan(6758 / 1024, {"enabled": True})["partitions"][3]["gib"], 64/1024)

    def test_cli_rejects_too_small_cleanly(self):
        import cli
        import io
        from contextlib import redirect_stderr
        errors = io.StringIO()
        with redirect_stderr(errors), self.assertRaises(SystemExit) as exc:
            cli.main(["partition-plan", "2", "--setup", "standard"])
        self.assertEqual(exc.exception.code, 2)
        self.assertIn("6694 MiB", errors.getvalue())

    def test_no_write_on_unsafe_target(self):
        with patch.object(media.op, "run") as run:
            for bus, size, exact in (("SATA", 8, True), ("USB", 1, True), ("USB", 8, False)):
                with self.assertRaises(ValueError):
                    media.create_minimal("invalid", {"bus":bus, "size":size * 1024**3},
                                         {"device_exact":exact, "rc7":True})
            run.assert_not_called()

    def test_only_boot_settings_selected_on_4060(self):
        import device_profile
        import gpu_config
        import rc7_assets
        import settings_model
        gpu = gpu_config.resolve("28A0", "13B91462", "RTX 4060 Laptop GPU")
        state = device_profile.minimal_settings(gpu)
        self.assertEqual({k for k, v in state["enabled"].items() if v}, {"unlocker_pass1", "unlocker_pass2"})
        self.assertTrue(device_profile.settings_for(gpu)["enabled"]["reg_game_mode"])
        unsupported = device_profile.minimal_settings(gpu_config.resolve("1B06"))
        self.assertFalse(any(unsupported["enabled"].values()))
        self.assertEqual(settings_model.render_tx_ini("E", rc7_assets.single_state(state), 2, device=gpu),
                         settings_model.render_tx_ini("E", rc7_assets.single_state(settings_model.defaults()), 2, device=gpu))

    def test_no_extra_packages_or_forced_boot(self):
        import tempfile
        from pathlib import Path
        import rc7_assets
        with tempfile.TemporaryDirectory() as path, patch.object(rc7_assets, "usb_records", return_value={}):
            root = Path(path)
            files = media.minimal_files(root, root, "config", "menuentry test {}")
            self.assertEqual(set(files), {media.profiles.GRUB, media.profiles.CFG})
            control = json.loads(files[media.profiles.CFG][1])["control"]
            self.assertIn({"VTOY_DEFAULT_SEARCH_ROOT": "/YUMI"}, control)
            self.assertFalse(any("VTOY_DEFAULT_IMAGE" in item for item in control))
