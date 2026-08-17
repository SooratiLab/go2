import unittest
from pathlib import Path


CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"


class FastLIOConfigTest(unittest.TestCase):
    def test_fixed_extrinsic_variant_changes_only_estimation_switch(self):
        online = (CONFIG_DIR / "mid360.yaml").read_text()
        fixed = (CONFIG_DIR / "mid360_fixed_extrinsic.yaml").read_text()

        self.assertIn("extrinsic_est_en: true", online)
        self.assertEqual(
            online.replace(
                "extrinsic_est_en: true",
                "extrinsic_est_en: false"),
            fixed)


if __name__ == "__main__":
    unittest.main()
