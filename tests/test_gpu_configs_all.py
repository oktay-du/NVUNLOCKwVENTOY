"""0.65: device-specific config for ALL GPUs, not only E/D."""
import json
import unittest
from pathlib import Path

import gpu_config as g
import settings_model as m

MODELS = json.loads(((Path(__file__).resolve().parents[1] / "src") / "models.json")
                    .read_text(encoding="utf-8"))


class AllGpus(unittest.TestCase):
    def test_every_catalog_device_resolves(self):
        devs = [k for k in MODELS if ":" not in k]
        self.assertEqual(len(devs), 159)
        for dev in devs:
            c = g.resolve(dev=dev, models=MODELS)
            self.assertTrue(c["device_exact"], dev)
            self.assertTrue(c["name"], dev)
            if c["rc7"]:
                self.assertIn(c["maker_family"],
                              ("16", "20", "30", "40"), dev)
                tx = m.render_tx_ini("E", m.defaults(), 1, device=c)
                for line in g.tx_expect(c):
                    self.assertIn(line, tx, (dev, line))
            else:  # Pascal/Blackwell: no invented tx.ini
                self.assertIsNone(c["maker_family"], dev)
                with self.assertRaises(ValueError):
                    m.render_tx_ini("E", m.defaults(), 1, device=c)

    def test_routes_by_device_id_not_name(self):
        # TU106-build GTX 1650: tu10x route despite GTX 16 name.
        c = g.resolve(dev="1F0A", name="GTX 1650")
        self.assertEqual((c["route"], c["maker_family"]),
                         ("tu10x", "20"))
        self.assertEqual(c["gpc_unlock"], "all-off")
        # TU116 GTX 1650: tpc only, quadro false.
        c = g.resolve(dev="2188", models=MODELS)
        self.assertEqual((c["route"], c["gpc_unlock"],
                          c["tpc_unlock"], c["quadro"]),
                         ("tu11x", None, "all-off", False))
        # Ampere/Ada: no gpc/tpc/rebar lines ever.
        for dev in ("2206", "2507", "2684", "28A0"):
            tx = m.render_tx_ini(
                "D", m.defaults(), 1,
                device=g.resolve(dev=dev, models=MODELS))
            self.assertNotIn("gpc_unlock", tx, dev)
            self.assertNotIn("tpc_unlock", tx, dev)
            self.assertNotIn("rebar =", tx, dev)
            self.assertIn("quadro = true", tx, dev)

    def test_known_two_unchanged(self):
        msi = g.resolve(dev="28A0", sub="13B91462", models=MODELS)
        self.assertEqual((msi["route"], msi["maker_family"],
                          msi["rtd3_required"]),
                         ("ad102", "40", True))
        asus = g.resolve(dev="1E90", sub="131F1043", models=MODELS)
        self.assertEqual((asus["route"], asus["maker_family"],
                          asus["gpc_unlock"], asus["rebar_arm"]),
                         ("tu10x", "20", "all-off", "auto"))
        self.assertIn("Max-Q", asus["name"])
        # Legacy letters still render the same two configs.
        self.assertIn("gpc_unlock = all-off",
                      m.render_tx_ini("D", m.defaults(), 1))
        self.assertNotIn("gpc_unlock",
                         m.render_tx_ini("E", m.defaults(), 1))

    def test_mobile_rtd3_and_unsupported(self):
        self.assertTrue(g.resolve(
            dev="2520", models=MODELS)["rtd3_required"])
        self.assertFalse(g.resolve(
            dev="2206", models=MODELS)["rtd3_required"])
        for dev in ("1C03", "2C02", "20B0"):  # Pascal/50/GA100
            self.assertFalse(g.resolve(dev=dev)["rc7"], dev)

    def test_studio_uses_device_not_family_fallback(self):
        src = ((Path(__file__).resolve().parents[1] / "src") / "Studio.py").read_text(
            encoding="utf-8")
        self.assertIn("gpu_config.from_card(current()", src)
        self.assertIn("_fam=_dcfg['maker_family']", src)
        self.assertNotIn("else '40'", src)


if __name__ == "__main__":
    unittest.main()
