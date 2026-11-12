import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "collector"))
import aggregate  # noqa: E402
import collect  # noqa: E402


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

    def test_signal_sources_and_precedence(self):
        src = {k: v["source"] for k, v in self.by_login.items()}
        self.assertEqual(src["nvdev"], "email")
        self.assertEqual(src["signoff-dev"], "signoff")      # noreply author, corporate Signed-off-by
        self.assertEqual(self.by_login["signoff-dev"]["company"], "Red Hat")
        self.assertEqual(src["event-dev"], "event_email")
        self.assertEqual(self.by_login["event-dev"]["company"], "AMD")
        self.assertEqual(src["org-dev"], "org")              # org beats the free-text profile company
        self.assertEqual(self.by_login["org-dev"]["company"], "SUSE")
        self.assertEqual(src["profile-dev"], "profile")
        self.assertEqual(src["nobody"], "unknown")

    def test_most_recent_email_wins(self):
        self.assertEqual(self.by_login["mover"]["company"], "Red Hat")

    def test_coverage_and_unmapped_domains(self):
        t = self.out["totals"]
        self.assertEqual(t["attribution"]["unknown"], 1)
        self.assertAlmostEqual(t["coverage"], 1 - 1 / t["contributors"], places=3)
        self.assertIn("example.org", self.out["unmapped_domains"])

    def test_bots_excluded(self):
        self.assertNotIn("dependabot[bot]", self.by_login)
        self.assertNotIn("renovate[bot]", self.by_login)

    def test_external_flag_and_counts(self):
        self.assertTrue(self.by_login["suse-dev"]["external"])
        self.assertFalse(self.by_login["nvdev"]["external"])
        self.assertFalse(self.by_login["nobody"]["external"])  # unknown is not counted as external
        s = self.by_login["suse-dev"]
        self.assertEqual((s["commits"], s["prs"], s["merged_prs"]), (1, 1, 1))
        self.assertEqual(self.out["totals"]["external_companies"], 3)  # SUSE, Red Hat, AMD

    def test_login_override_wins(self):
        cfg = aggregate.load_cfg(ROOT / "config" / "affiliations.json")
        cfg["login_overrides"] = {"nobody": "Acme"}
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg)
        self.assertEqual({c["login"]: c for c in out["contributors"]}["nobody"]["company"], "Acme")


class TrailerTest(unittest.TestCase):
    def test_signoff_parsing(self):
        msg = "fix: x\n\nSigned-off-by: A Dev <A@NVIDIA.com>\nCo-authored-by: B <b@other.com>\nsigned-off-by: C <c@suse.com>"
        self.assertEqual(collect.signoff_emails(msg), ["a@nvidia.com", "c@suse.com"])
        self.assertEqual(collect.signoff_emails(None), [])


class DotenvTest(unittest.TestCase):
    def test_load_dotenv(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / ".env"
            f.write_text('# comment\nDS_T1=abc\nexport DS_T2="quoted"\nDS_T3=\nDS_T4=from_file\n')
            os.environ["DS_T4"] = "from_env"
            try:
                collect.load_dotenv(f)
                self.assertEqual(os.environ["DS_T1"], "abc")
                self.assertEqual(os.environ["DS_T2"], "quoted")
                self.assertNotIn("DS_T3", os.environ)            # empty values ignored
                self.assertEqual(os.environ["DS_T4"], "from_env")  # real environment wins
            finally:
                for k in ("DS_T1", "DS_T2", "DS_T3", "DS_T4"):
                    os.environ.pop(k, None)


if __name__ == "__main__":
    unittest.main()
