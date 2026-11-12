import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "collector"))
import aggregate  # noqa: E402


class AggregateTest(unittest.TestCase):
    def setUp(self):
        cfg = aggregate.load_cfg(ROOT / "config" / "affiliations.json")
        self.out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg)
        self.by_login = {c["login"]: c for c in self.out["contributors"]}

    def test_affiliation_sources(self):
        self.assertEqual(self.by_login["nvdev"]["company"], "NVIDIA")          # email domain
        self.assertEqual(self.by_login["suse-dev"]["company"], "SUSE")         # email domain
        self.assertEqual(self.by_login["profile-dev"]["company"], "NVIDIA")    # profile "@NVIDIA" alias
        self.assertEqual(self.by_login["nobody"]["company"], aggregate.UNKNOWN)

    def test_bots_excluded(self):
        self.assertNotIn("dependabot[bot]", self.by_login)
        self.assertNotIn("renovate[bot]", self.by_login)

    def test_external_flag_and_counts(self):
        self.assertTrue(self.by_login["suse-dev"]["external"])
        self.assertFalse(self.by_login["nvdev"]["external"])
        self.assertFalse(self.by_login["nobody"]["external"])  # unknown is not counted as external
        s = self.by_login["suse-dev"]
        self.assertEqual((s["commits"], s["prs"], s["merged_prs"]), (1, 1, 1))
        self.assertEqual(self.out["totals"]["external_companies"], 1)

    def test_login_override_wins(self):
        cfg = aggregate.load_cfg(ROOT / "config" / "affiliations.json")
        cfg["login_overrides"] = {"nobody": "Acme"}
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg)
        self.assertEqual({c["login"]: c for c in out["contributors"]}["nobody"]["company"], "Acme")


if __name__ == "__main__":
    unittest.main()
