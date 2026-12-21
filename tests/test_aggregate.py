# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
import re
import sys
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "collector"))
import aggregate  # noqa: E402
import collect  # noqa: E402
import repo_config  # noqa: E402


class AggregateTest(unittest.TestCase):
    def setUp(self):
        cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
        self.out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg)
        self.by_login = {c["login"]: c for c in self.out["contributors"]}

    def test_affiliation_sources(self):
        self.assertEqual(self.by_login["nvdev"]["company"], "NVIDIA")          # email domain
        self.assertEqual(self.by_login["suse-dev"]["company"], "SUSE")         # email domain
        self.assertEqual(self.by_login["profile-dev"]["company"], aggregate.UNKNOWN)  # "@NVIDIA" typed on the profile does not make anyone NVIDIA
        self.assertEqual(self.by_login["nobody"]["company"], aggregate.UNKNOWN)

    def test_signal_sources_and_precedence(self):
        src = {k: v["source"] for k, v in self.by_login.items()}
        self.assertEqual(src["nvdev"], "email")
        self.assertEqual(src["signoff-dev"], "signoff")      # noreply author, corporate Signed-off-by
        self.assertEqual(self.by_login["signoff-dev"]["company"], "Red Hat")
        self.assertEqual(src["nosignal-dev"], "unknown")      # nothing on the profile names a company
        self.assertEqual(self.by_login["nosignal-dev"]["company"], aggregate.UNKNOWN)
        self.assertEqual(src["org-dev"], "org")
        self.assertEqual(self.by_login["org-dev"]["company"], "SUSE")
        self.assertEqual(src["profile-dev"], "unknown")      # NVIDIA typed on the profile is not a signal
        self.assertEqual(src["nobody"], "unknown")

    def test_most_recent_email_wins(self):
        self.assertEqual(self.by_login["mover"]["company"], "Red Hat")

    def test_coverage_and_unmapped_domains(self):
        t = self.out["totals"]
        self.assertEqual(t["attribution"]["unknown"], 4)  # nobody, commenter-only, nosignal-dev, profile-dev
        self.assertAlmostEqual(t["coverage"], 1 - 4 / t["contributors"], places=3)
        self.assertIn("example.org", self.out["unmapped_domains"])

    def test_subdomain_of_a_mapped_domain_has_the_same_company(self):
        m = {"nvidia.com": "NVIDIA", "ox.ac.uk": "University of Oxford", "eng.ox.ac.uk": "Oxford Engineering"}
        self.assertEqual(aggregate.company_of_domain("nvidia.com", m), "NVIDIA")
        self.assertEqual(aggregate.company_of_domain("ipp1-0265.ipp1a1.colossus.NVIDIA.com", m), "NVIDIA")
        self.assertEqual(aggregate.company_of_domain("robots.ox.ac.uk", m), "University of Oxford")
        self.assertEqual(aggregate.company_of_domain("eng.ox.ac.uk", m), "Oxford Engineering")  # the exact entry wins
        self.assertIsNone(aggregate.company_of_domain("nvidia.com.example.org", m))
        self.assertIsNone(aggregate.company_of_domain("com", m))

    def test_unmapped_domains_are_capped(self):
        self.assertGreater(aggregate.UNMAPPED_DOMAINS, 25)
        aggregate.UNMAPPED_DOMAINS, was = 0, aggregate.UNMAPPED_DOMAINS
        try:
            out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml"))
        finally:
            aggregate.UNMAPPED_DOMAINS = was
        self.assertEqual(out["unmapped_domains"], {})

    def test_bots_excluded(self):
        self.assertNotIn("dependabot[bot]", self.by_login)
        self.assertNotIn("renovate[bot]", self.by_login)

    def test_issue_and_comment_counts(self):
        s = self.by_login["suse-dev"]
        self.assertEqual((s["issues"], s["issue_comments"], s["pr_comments"], s["prs"], s["commits"]), (1, 0, 1, 1, 1))
        self.assertEqual(self.by_login["nvdev"]["issue_comments"], 2)
        self.assertEqual(self.by_login["commenter-only"]["pr_comments"], 1)  # comment-only people are contributors too

    def test_contributions_count_direct_commits(self):
        s = self.by_login["suse-dev"]
        self.assertEqual(s["contributions"], 4)  # 1 direct commit + 1 PR + 1 issue + 1 PR comment; the 2 self-comments are not counted
        self.assertEqual(self.by_login["nvdev"]["contributions"], 3)  # 1 direct commit + 2 issue comments
        self.assertEqual(self.out["counted"], list(aggregate.DEFAULT_COUNTED))

    def test_counted_types_are_configurable(self):
        cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg, counted=("commit",))
        by = {c["login"]: c for c in out["contributors"]}
        self.assertEqual(by["nvdev"]["contributions"], 1)
        self.assertEqual(by["suse-dev"]["contributions"], 1)
        co = {c["company"]: c for c in out["companies"]}
        self.assertEqual(co["SUSE"]["contributions"], 2)  # suse-dev plus org-dev (Rancher org)

    def test_monthly_contributions(self):
        m = self.out["monthly"]["SUSE"]["2026-10"]
        self.assertEqual(m["contributions"], 4)
        self.assertEqual(m["issue_comments"], 0)

    def test_self_comments_excluded_unless_configured(self):
        cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg, exclude_self_comments=False)
        by = {c["login"]: c for c in out["contributors"]}
        self.assertEqual(by["suse-dev"]["issue_comments"], 2)
        self.assertEqual(by["suse-dev"]["contributions"], 6)
        self.assertEqual(self.out["exclude_self_comments"], True)

    def test_activity_rows_reconcile_with_totals(self):
        act = self.out["activity"]
        self.assertEqual(act["kinds"], list(aggregate.KINDS))
        self.assertEqual(act["repos"], ["demo"])
        totals = {}
        for row in act["rows"]:
            tot = totals.setdefault(row[0], [0] * len(aggregate.KINDS))
            for i, n in enumerate(row[3:]):
                tot[i] += n
        for i, c in enumerate(self.out["contributors"]):
            expect = [c[aggregate.FIELD[k]] for k in aggregate.KINDS]
            self.assertEqual(totals.get(i, [0] * 5), expect, c["id"])
        days = [r[2] for r in act["rows"]]
        self.assertEqual(days, sorted(days))
        self.assertTrue(all(len(d) == 10 for d in days))

    def test_repo_row_counts(self):
        row = self.out["repos"][0]
        self.assertEqual(row["contributors"], 9)
        self.assertEqual(row["external_contributors"], 8)  # everyone but the one NVIDIA person, incl. 4 with no company
        self.assertEqual(row["external_companies"], 2)     # SUSE, Red Hat; NVIDIA and unknown excluded

    def test_profile_text_names_a_company_but_never_nvidia(self):
        cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
        p = {"emails": {}, "signoffs": {}}
        for text in ("NVIDIA", "Nvidia", " @NVIDIA ", "@nvidia", "@NVIDIA-AI-IOT", "NVIDIA Research", "Formerly NVIDIA", "Formerly Run.ai", "Unemployed", "Independent", "Independent Software Engineer", "student", "A Student", "PhD Student at MIT", "Student @MIT", "CS student", "Retired", "Retired from Acme", ""):
            self.assertEqual(aggregate.resolve_company("x", p, {"company": text}, cfg), (aggregate.UNKNOWN, "unknown"), text)
        for text in ("Independent Security Labs", "Student Beans", "Retired Games", "Studentbeans"):  # an employer whose name starts with a status word
            self.assertEqual(aggregate.resolve_company("x", p, {"company": text}, cfg), (text, "profile"), text)
        for text, shown in (("Run:ai", "Run:ai"), ("RunAI", "Run:ai"), (" @runai ", "Run:ai"), ("Run:ai Labs", "Run:ai Labs")):  # Run:ai is an ordinary company on a profile, not NVIDIA
            self.assertEqual(aggregate.resolve_company("x", p, {"company": text}, cfg), (shown, "profile"), text)
        self.assertEqual(aggregate.resolve_company("x", p, {"company": "NVIDIA", "orgs": ["nvidia"]}, cfg), ("NVIDIA", "org"))        # NVIDIA org membership is what makes NVIDIA
        self.assertEqual(aggregate.resolve_company("x", p, {"company": "Run:ai", "orgs": ["nvidia"]}, cfg), ("NVIDIA", "org"))       # a Run:ai person who joins the org becomes NVIDIA
        self.assertEqual(aggregate.resolve_company("x", {"emails": {"x@run.ai": "2026-01-01"}, "signoffs": {}}, {}, cfg), (aggregate.UNKNOWN, "unknown"))  # run.ai is not mapped
        self.assertEqual(aggregate.resolve_company("x", p, {"company": "@upbound"}, cfg), ("upbound", "profile"))
        self.assertEqual(aggregate.resolve_company("x", p, {"company": "CMU Silicon Valley"}, cfg), ("CMU Silicon Valley", "profile"))
        self.assertEqual(aggregate.resolve_company("x", p, {"company": " red hat "}, cfg), ("Red Hat", "profile"))  # the configured spelling
        self.assertEqual(aggregate.resolve_company("x", {"emails": {"x@suse.com": "2026-01-01"}, "signoffs": {}}, {"company": "Acme"}, cfg), ("SUSE", "email"))  # a company email wins

    def test_load_metrics_rejects_unknown_type(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "m.json"
            f.write_text('{"counted": ["pr", "likes"]}')
            with self.assertRaises(SystemExit):
                aggregate.load_metrics(f)
        self.assertEqual(aggregate.load_metrics(ROOT / "config" / "metrics.yml"), (aggregate.DEFAULT_COUNTED, True))

    def test_external_flag_and_counts(self):
        self.assertTrue(self.by_login["suse-dev"]["external"])
        self.assertFalse(self.by_login["nvdev"]["external"])
        self.assertFalse(self.by_login["nobody"]["external"])  # unknown is not counted as external
        s = self.by_login["suse-dev"]
        self.assertEqual((s["commits"], s["prs"], s["merged_prs"]), (1, 1, 1))
        self.assertEqual(self.out["totals"]["external_companies"], 2)  # SUSE, Red Hat

    def test_login_override_wins(self):
        cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
        cfg["login_overrides"] = {"nobody": "Acme"}
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg)
        self.assertEqual({c["login"]: c for c in out["contributors"]}["nobody"]["company"], "Acme")


class TrailerTest(unittest.TestCase):
    def test_signoff_parsing(self):
        msg = "fix: x\n\nSigned-off-by: A Dev <A@NVIDIA.com>\nCo-authored-by: B <b@other.com>\nsigned-off-by: C <c@suse.com>"
        self.assertEqual(collect.signoff_emails(msg), ["a@nvidia.com", "c@suse.com"])
        self.assertEqual(collect.signoff_emails(None), [])


class CommentTest(unittest.TestCase):
    def test_slim_comment_classifies_target_from_url(self):
        pr = collect.slim_comment({"id": 1, "user": {"login": "a"}, "created_at": "2026-01-01T00:00:00Z", "body": "secret text",
                                   "html_url": "https://github.com/o/r/pull/7#issuecomment-1",
                                   "issue_url": "https://api.github.com/repos/o/r/issues/7"})
        issue = collect.slim_comment({"id": 2, "user": {"login": "a"}, "created_at": "2026-01-01T00:00:00Z",
                                      "html_url": "https://github.com/o/r/issues/3#issuecomment-2",
                                      "issue_url": "https://api.github.com/repos/o/r/issues/3"})
        review = collect.slim_comment({"id": 3, "user": None, "created_at": "2026-01-01T00:00:00Z",
                                       "html_url": "https://github.com/o/r/pull/7#discussion_r3",
                                       "pull_request_url": "https://api.github.com/repos/o/r/pulls/7"})
        self.assertEqual((pr["target"], pr["number"]), ("pr", 7))
        self.assertEqual((issue["target"], issue["number"]), ("issue", 3))
        self.assertEqual((review["target"], review["number"], review["login"]), ("pr", 7, None))
        self.assertNotIn("body", pr)  # comment text is never stored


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


class NormalizeCompaniesTest(unittest.TestCase):
    def setUp(self):
        self.cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")

    def profile(self, text):
        return aggregate.resolve_company("x", {"emails": {}, "signoffs": {}}, {"company": text}, self.cfg)[0]

    def test_company_key_ignores_case_punctuation_and_legal_forms(self):
        key = aggregate.company_key
        self.assertEqual(key("Red Hat, Inc."), key("red hat"))
        self.assertEqual(key("Fujitsu Limited"), key("Fujitsu"))
        self.assertNotEqual(key("Together AI"), key("Together Labs"))
        self.assertEqual(key("Inc."), "inc.")  # a name that is only a legal form is kept as it is

    def test_company_key_keeps_letters_of_every_script(self):
        key = aggregate.company_key
        self.assertNotEqual(key("東京 Labs"), key("大阪 Labs"))
        self.assertNotEqual(key("Яндекс"), key("Сбер"))
        self.assertEqual(key("Café Inc."), key("CAFÉ"))
        counts = aggregate.Counter({"東京 Labs": 1, "大阪 Labs": 1})
        self.assertEqual(aggregate.merge_variants(counts, self.cfg), {})

    def test_variants_merge_into_the_most_common_spelling(self):
        counts = aggregate.Counter({"Acme": 3, "ACME Inc.": 1, "acme corp": 1, "Other": 2})
        self.assertEqual(aggregate.merge_variants(counts, self.cfg), {"ACME Inc.": "Acme", "acme corp": "Acme"})

    def test_a_name_the_config_knows_wins_over_a_more_common_spelling(self):
        counts = aggregate.Counter({"Red Hat Inc.": 5, "Red Hat": 1})
        self.assertEqual(aggregate.merge_variants(counts, self.cfg), {"Red Hat Inc.": "Red Hat"})

    def test_a_configured_name_wins_even_if_nobody_writes_it_that_way(self):
        counts = aggregate.Counter({"Red Hat Inc.": 5, "RED HAT LTD": 1})
        self.assertEqual(aggregate.merge_variants(counts, self.cfg), {"Red Hat Inc.": "Red Hat", "RED HAT LTD": "Red Hat"})

    def test_a_single_variant_of_a_configured_name_is_renamed(self):
        self.assertEqual(aggregate.merge_variants(aggregate.Counter({"Red Hat Inc.": 1}), self.cfg), {"Red Hat Inc.": "Red Hat"})
        self.assertEqual(aggregate.merge_variants(aggregate.Counter({"Red Hat": 1}), self.cfg), {})

    def test_configured_names_that_share_a_key_resolve_to_one(self):
        cfg = {"internal_companies": ["Acme Inc"], "canonical": {"acme": "Acme", "acme inc": "Acme Inc"}}
        self.assertEqual(aggregate.configured_names(cfg), {"acme": "Acme Inc"})  # an internal company wins
        cfg["internal_companies"] = []
        self.assertEqual(aggregate.configured_names(cfg), {"acme": "Acme"})      # otherwise the first alphabetically

    def test_unaffiliated_and_different_companies_are_not_merged(self):
        counts = aggregate.Counter({aggregate.UNKNOWN: 4, "Weave": 1, "Weaviate": 1})
        self.assertEqual(aggregate.merge_variants(counts, self.cfg), {})

    def test_aliases_fix_brand_spellings(self):
        self.assertEqual([aggregate.apply_alias(x, self.cfg) for x in ("aws", "Aws", "VMWARE", "vmware", "Lambda.ai")], ["AWS", "AWS", "VMware", "VMware", "Lambda"])

    def test_aliases_apply_after_the_profile_prefix_is_removed(self):
        self.assertEqual([aggregate.apply_alias(x, self.cfg) for x in ("@Lambda.ai", " @Mistral ", "@AWS")], ["Lambda", "Mistral AI", "AWS"])

    def test_aliases_apply_to_every_signal(self):
        cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
        cfg["login_overrides"]["nvdev"] = "Mistral"  # a manual mapping, not a profile
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg)
        self.assertEqual({c["login"]: c for c in out["contributors"]}["nvdev"]["company"], "Mistral AI")

    def test_aliases_apply_to_a_manual_mapping_with_a_leading_at(self):
        for text, want in (("@Mistral", "Mistral AI"), (" @Lambda.ai ", "Lambda"), ("@nvidia", "NVIDIA"), ("@Unlisted Co", "@Unlisted Co")):
            self.assertEqual(aggregate.apply_alias(text, self.cfg), want, text)
        cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
        cfg["login_overrides"]["nvdev"] = "@Mistral"
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg)
        self.assertEqual({c["login"]: c for c in out["contributors"]}["nvdev"]["company"], "Mistral AI")


class RealConfigPolicyTest(unittest.TestCase):
    """config/affiliations.yml names a company only through @nvidia.com email, an NVIDIA-owned org, or a person's own pull request."""

    def test_the_shipped_config_maps_nvidia_only_by_nvidia_com_and_nvidia_orgs(self):
        import yaml
        raw = yaml.safe_load((ROOT / "config" / "affiliations.yml").read_text(encoding="utf-8"))
        self.assertEqual([d for d, c in raw["email_domains"].items() if c == "NVIDIA"], ["nvidia.com"])  # only nvidia.com: no Run:ai, no misspellings
        self.assertEqual({o for o, c in raw["org_companies"].items() if c == "NVIDIA"}, {"nvidia", "dsx-ai-factory"})  # the NVIDIA-owned orgs
        self.assertEqual(raw["org_companies"]["redhat"], "Red Hat")  # other companies map their own orgs too
        self.assertIn("non_companies", raw)  # profile text that is not an employer is skipped
        self.assertIn("opt_out", raw)  # the list people add themselves to (see docs/affiliation.md#leaving-the-dashboard)

    def test_the_shipped_config_does_not_map_addresses_that_tools_or_customers_use(self):
        import yaml
        raw = yaml.safe_load((ROOT / "config" / "affiliations.yml").read_text(encoding="utf-8"))
        for domain in ("cursor.com", "openai.com", "bloomberg.net"):  # AI agents commit and sign off as cursoragent@cursor.com or noreply@openai.com; Terminal customers get bloomberg.net
            self.assertNotIn(domain, raw["email_domains"])

    def test_the_shipped_config_resolves_nvidia_by_email_or_org_only(self):
        cfg = aggregate.load_cfg(ROOT / "config" / "affiliations.yml")
        p = {"emails": {"dev@nvidia.com": "2026-01-01"}, "signoffs": {}}
        self.assertEqual(aggregate.resolve_company("x", p, {}, cfg), ("NVIDIA", "email"))
        self.assertEqual(aggregate.resolve_company("x", {"emails": {}, "signoffs": {"a@nvidia.com": "2026-01-01"}}, {}, cfg), ("NVIDIA", "signoff"))
        self.assertEqual(aggregate.resolve_company("x", {"emails": {}, "signoffs": {}}, {"orgs": ["dsx-ai-factory"]}, cfg), ("NVIDIA", "org"))
        self.assertEqual(aggregate.resolve_company("x", {"emails": {"dev@redhat.com": "2026-01-01"}, "signoffs": {}}, {}, cfg), ("Red Hat", "email"))  # a company email names the company
        self.assertEqual(aggregate.resolve_company("x", {"emails": {}, "signoffs": {}}, {"orgs": ["redhat"]}, cfg), ("Red Hat", "org"))
        self.assertEqual(aggregate.resolve_company("x", {"emails": {}, "signoffs": {}}, {"orgs": ["redhat"], "email": "x@suse.com"}, cfg), ("SUSE", "profile_email"))  # a profile email beats an org
        self.assertEqual(aggregate.resolve_company("x", {"emails": {}, "signoffs": {}}, {"orgs": ["redhat"], "company": "Acme"}, cfg), ("Red Hat", "org"))  # and an org beats the profile text
        none = {"emails": {}, "signoffs": {}}
        self.assertEqual(aggregate.resolve_company("x", none, {"company": "Run:ai"}, cfg), ("Run:ai", "profile"))           # Run:ai on a profile is a company of its own
        self.assertEqual(aggregate.resolve_company("x", none, {"company": "RunAI", "orgs": ["nvidia"]}, cfg), ("NVIDIA", "org"))  # until they join the NVIDIA org
        for p, profile in (({"emails": {"dev@run.ai": "2026-01-01"}, "signoffs": {}}, {}),                      # run.ai is not an NVIDIA signal
                           (none, {"company": "NVIDIA"}), (none, {"company": "@NVIDIA"}),                      # nor is NVIDIA typed on a profile
                           ({"emails": {"dev@nvdia.com": "2026-01-01"}, "signoffs": {}}, {}),
                           ({"emails": {}, "signoffs": {}}, {"orgs": ["kubernetes", "cncf"]}),  # not a company's own org
                           ({"emails": {}, "signoffs": {}}, {"company": "NVIDIA Research"})):  # longer profile text does not name NVIDIA
            self.assertEqual(aggregate.resolve_company("x", p, profile, cfg), (aggregate.UNKNOWN, "unknown"))


if __name__ == "__main__":
    unittest.main()


class RepoListTest(unittest.TestCase):
    def test_load_repos_skips_comments(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "repos.yml"
            f.write_text("# header\nrepos:\n  - a/one\n  # - a/off\n  - NVIDIA/two   # trailing note\n")
            self.assertEqual(collect.load_repos(f), ["a/one", "NVIDIA/two"])
            f.write_text("repos:\n  # - a/off\n")
            with self.assertRaises(SystemExit):
                collect.load_repos(f)


class StartTest(unittest.TestCase):
    def test_the_data_start_reaches_the_page_as_window_since(self):
        import json
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "raw"
            shutil.copytree(ROOT / "tests" / "fixtures" / "raw", raw)
            meta = json.loads((raw / "meta.json").read_text()) if (raw / "meta.json").exists() else {}
            meta.pop("since", None)
            (raw / "meta.json").write_text(json.dumps({**meta, "start": "2024-03-01"}))
            out = aggregate.aggregate(raw, aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml"))
        self.assertEqual(out["window"]["since"], "2024-03-01")
        self.assertNotIn("start", out["window"])


    def _load(self, text):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "repos.yml"
            f.write_text(text)
            return collect.load_start(f)

    def test_start_is_read_from_the_config_as_text(self):
        self.assertEqual(self._load("start: 2025-01-01\nrepos:\n  - a/one\n"), "2025-01-01")  # YAML reads it as a date
        self.assertEqual(self._load('start: "2019-02-26"\nrepos:\n  - a/one\n'), "2019-02-26")

    def test_a_bad_start_stops_the_run(self):
        for text in ("start: soon\nrepos:\n  - a/one\n", "start: 2025-13-40\nrepos:\n  - a/one\n"):
            with self.assertRaises(SystemExit):
                self._load(text)

    def test_the_real_config_has_no_start_or_a_real_one(self):
        start = collect.load_start()
        self.assertTrue(start is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", start))


class RepoStartTest(unittest.TestCase):
    def _cfg(self, text):
        import yaml
        return yaml.safe_load(text)

    def test_a_repo_is_a_name_or_a_name_with_its_own_start(self):
        cfg = self._cfg("start: 2025-01-01\nrepos:\n  - a/one\n  - {repo: NVIDIA/gpu-operator, start: 2019-02-26}\n  - {repo: a/two}\n")
        self.assertEqual(repo_config.repo_entries(cfg), [("a/one", None), ("NVIDIA/gpu-operator", "2019-02-26"), ("a/two", None)])

    def test_bad_entries_stop_the_run(self):
        for text in ("repos:\n  - {repo: a/one, start: soon}\n", "repos:\n  - {repo: a/one, start: 2019-13-40}\n",
                     "repos:\n  - {repo: a/one, since: 2019-01-01}\n", "repos:\n  - {start: 2019-01-01}\n",
                     "repos:\n  - a/one\n  - {repo: A/One, start: 2019-01-01}\n", "repos:\n  - [a/one]\n"):
            import tempfile
            with tempfile.TemporaryDirectory() as d:
                f = Path(d) / "repos.yml"
                f.write_text(text)
                with self.assertRaises(SystemExit, msg=text):
                    collect.load_repos(f)  # YAML itself refuses 2019-13-40; the rest are refused by repo_entries

    def test_the_loaders_read_the_names_and_the_own_starts(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "repos.yml"
            f.write_text("start: 2025-01-01\nrepos:\n  - a/one\n  - {repo: b/two, start: 2019-02-26}\ngroups:\n  - name: G\n    repos: [a/one, b/two]\n")
            self.assertEqual(collect.load_repos(f), ["a/one", "b/two"])
            self.assertEqual(collect.load_repo_starts(f), {"b/two": "2019-02-26"})
            self.assertEqual(collect.load_start(f), "2025-01-01")
            self.assertEqual(aggregate.load_groups(f), [("G", ["a/one", "b/two"])])  # groups still match a repo given with its own start

    def test_start_is_optional(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "repos.yml"
            f.write_text("repos:\n  - a/one\n")
            self.assertIsNone(collect.load_start(f))

    def test_a_repo_begins_at_its_oldest_commit_or_its_creation_day(self):
        commit = lambda day: {"commit": {"author": {"date": day + "T10:00:00Z"}}}
        pages = {"first": ([commit("2021-05-01")], '<L>; rel="next", <last>; rel="last"'), "last": ([commit("2017-04-14")], "")}

        def fake_get(url, token, retries=4):
            return pages["first"] if url.endswith("/commits?per_page=1") else pages[url]

        real = collect.get
        collect.get = fake_get
        try:
            self.assertEqual(collect.repo_begins("o/a", "2019-02-26T00:00:00Z", None), "2017-04-14")      # imported history older than the repo
            pages["last"] = ([commit("2020-01-01")], "")
            self.assertEqual(collect.repo_begins("o/a", "2019-02-26T00:00:00Z", None), "2019-02-26")      # the repo is older than its commits
            pages["last"] = ([commit("1970-01-01")], "")
            self.assertEqual(collect.repo_begins("o/a", "2019-02-26T00:00:00Z", None), "2019-02-26")      # a forged date is ignored
            collect.get = lambda url, token, retries=4: ([], "")                                          # an empty repository
            self.assertEqual(collect.repo_begins("o/a", "2019-02-26T00:00:00Z", None), "2019-02-26")
            one = [commit("2018-03-03")]
            collect.get = lambda url, token, retries=4: (one, "")                                         # a single commit, no last page
            self.assertEqual(collect.repo_begins("o/a", "2019-02-26T00:00:00Z", None), "2018-03-03")
        finally:
            collect.get = real

    def test_the_real_config_still_loads(self):
        names = collect.load_repos()
        self.assertTrue(set(collect.load_repo_starts()) <= set(names))

    def test_the_cache_is_not_reused_when_a_repos_own_start_changes(self):
        import json
        import tempfile
        from datetime import datetime, timezone
        now = datetime(2026, 11, 12, 20, 0, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.json").write_text("{}")
            meta = {"start": "2025-01-01", "repo_starts": {"o/a": "2019-01-01"}, "collected_at": "2026-11-12T00:00:00Z", "repos": ["o/a"],
                    "complete": True, "max_pages": None, "skip_users": False}
            (Path(d) / "meta.json").write_text(json.dumps(meta))
            self.assertEqual(collect.fresh_cache(d, ["o/a"], "2025-01-01", 24, now, {"o/a": "2019-01-01"}), "2026-11-12T00:00:00Z")
            self.assertIsNone(collect.fresh_cache(d, ["o/a"], "2025-01-01", 24, now, {"o/a": "2018-01-01"}))  # changed
            self.assertIsNone(collect.fresh_cache(d, ["o/a"], "2025-01-01", 24, now, None))                   # removed

    def test_only_the_repo_whose_start_changed_is_fetched_in_full(self):
        import tempfile
        calls = []

        def fake_get(url, token, retries=4):
            full = url.split("/repos/")[1]
            full = {"old-owner/a": "new-owner/a"}.get(full, full)  # a renamed or transferred repo answers under its new name
            return {"name": full.split("/")[1], "full_name": full, "description": "", "stargazers_count": 0, "forks_count": 0, "archived": False,
                    "pushed_at": "2026-11-12T00:00:00Z", "html_url": "u"}, {}

        def fake_collect_repo(full_name, token, start, wm, old, max_pages=None):
            calls.append((full_name, start, wm is None))
            return {"commits": [], "prs": [], "issues": [], "comments": []}

        names = ["old-owner/a", "o/b"]
        saved = (collect.get, collect.collect_repo, collect.load_repos, collect.load_start, collect.load_repo_starts)
        collect.get, collect.collect_repo, collect.load_repos, collect.load_start = fake_get, fake_collect_repo, lambda: names, lambda: "2025-01-01"
        try:
            with tempfile.TemporaryDirectory() as d:
                args = ["--out", d, "--skip-users", "--max-age-hours", "0"]
                collect.load_repo_starts = lambda: {"old-owner/a": "2019-01-01"}
                collect.main(args)
                self.assertEqual(calls, [("new-owner/a", "2019-01-01", True), ("o/b", "2025-01-01", True)])   # first run: everything, each from its own start
                calls.clear()
                collect.main(args)
                self.assertEqual(calls, [("new-owner/a", "2019-01-01", False), ("o/b", "2025-01-01", False)])  # unchanged: both incremental
                calls.clear()
                collect.load_repo_starts = lambda: {"old-owner/a": "2018-01-01"}
                collect.main(args)
                self.assertEqual(calls, [("new-owner/a", "2018-01-01", True), ("o/b", "2025-01-01", False)])   # only o/a is fetched in full
        finally:
            collect.get, collect.collect_repo, collect.load_repos, collect.load_start, collect.load_repo_starts = saved


class NoStartTest(unittest.TestCase):
    def test_with_no_start_each_repo_is_collected_from_its_own_beginning_and_that_is_kept(self):
        import json
        import tempfile
        calls, begins_asked = [], []

        def fake_get(url, token, retries=4):
            full = url.split("/repos/")[1].split("/commits")[0]
            if "/commits" in url:
                begins_asked.append(full)
                return [{"commit": {"author": {"date": {"o/a": "2017-04-14", "o/b": "2025-06-01"}[full] + "T00:00:00Z"}}}], ""
            return {"name": full.split("/")[1], "full_name": full, "description": "", "stargazers_count": 0, "forks_count": 0, "archived": False,
                    "pushed_at": "2026-11-12T00:00:00Z", "html_url": "u", "created_at": "2025-06-01T00:00:00Z" if full == "o/b" else "2019-02-26T00:00:00Z"}, ""

        def fake_collect_repo(full_name, token, start, wm, old, max_pages=None):
            calls.append((full_name, start))
            return {"commits": [], "prs": [], "issues": [], "comments": []}

        saved = (collect.get, collect.collect_repo, collect.load_repos, collect.load_start, collect.load_repo_starts)
        collect.get, collect.collect_repo, collect.load_repos, collect.load_start, collect.load_repo_starts = (
            fake_get, fake_collect_repo, lambda: ["o/a", "o/b"], lambda: None, lambda: {})
        try:
            with tempfile.TemporaryDirectory() as d:
                args = ["--out", d, "--skip-users", "--max-age-hours", "0"]
                collect.main(args)
                self.assertEqual(calls, [("o/a", "2017-04-14"), ("o/b", "2025-06-01")])   # the older of its oldest commit and its creation
                collect.main(args)
                self.assertEqual(begins_asked, ["o/a", "o/b"])                              # worked out once, then kept in the state
                self.assertIsNone(json.loads((Path(d) / "meta.json").read_text())["start"])
        finally:
            collect.get, collect.collect_repo, collect.load_repos, collect.load_start, collect.load_repo_starts = saved

    def test_an_own_start_earlier_than_the_global_one_moves_the_data_start(self):
        import json
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "raw"
            shutil.copytree(ROOT / "tests" / "fixtures" / "raw", raw)
            cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
            (raw / "meta.json").write_text(json.dumps({"start": "2025-01-01", "repo_state": {"demo": {"start": "2020-01-01"}}}))
            self.assertEqual(aggregate.aggregate(raw, cfg)["window"]["since"], "2020-01-01")
            (raw / "meta.json").write_text(json.dumps({"start": "2025-01-01"}))  # older metadata with no repo state
            self.assertEqual(aggregate.aggregate(raw, cfg)["window"]["since"], "2025-01-01")

    def test_each_repo_row_carries_the_day_its_history_begins(self):
        import json
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "raw"
            shutil.copytree(ROOT / "tests" / "fixtures" / "raw", raw)
            cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
            (raw / "meta.json").write_text(json.dumps({"start": None, "repo_state": {"demo": {"start": "2019-02-26"}}}))
            self.assertEqual(aggregate.aggregate(raw, cfg)["repos"][0]["start"], "2019-02-26")
            (raw / "meta.json").write_text(json.dumps({"start": "2025-01-01"}))  # older metadata with no repo state
            self.assertIsNone(aggregate.aggregate(raw, cfg)["repos"][0]["start"])

    def test_the_data_start_is_where_the_earliest_tracked_repo_begins(self):
        import json
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "raw"
            shutil.copytree(ROOT / "tests" / "fixtures" / "raw", raw)
            (raw / "meta.json").write_text(json.dumps({"start": None, "repo_state": {"demo": {"start": "2019-02-26"}, "removed": {"start": "2017-04-14"}}}))
            out = aggregate.aggregate(raw, aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml"))
        self.assertEqual(out["window"]["since"], "2019-02-26")  # a repo that is no longer tracked does not move the start


class MissingDataTest(unittest.TestCase):
    def test_aggregate_without_collected_data_explains_what_to_do(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as cm:
                aggregate.aggregate(d, aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml"))
            self.assertIn("devstats.py", str(cm.exception))


class RecentEventsTest(unittest.TestCase):
    def test_only_events_inside_the_window_keep_their_timestamp(self):
        ev = [("a", "pr", "r1", "2026-11-12T10:30:45Z", False),
              ("a", "pr_comment", "r1", "2026-11-10T09:00:00Z", False),   # 49.5h before as_of: dropped
              ("b", "issue", "r2", "2026-11-11T12:00:00Z", False)]
        out = aggregate.recent_events(ev, {"a": 0, "b": 1}, {"r1": 0, "r2": 1}, "2026-11-12T22:00:00Z")
        self.assertEqual(out, [[1, 1, "2026-11-11T12:00", 2], [0, 0, "2026-11-12T10:30", 1]])


class CollectCacheTest(unittest.TestCase):
    def _out(self, d, **meta):
        import json
        (Path(d) / "a.json").write_text("{}")
        base = {"start": "2025-01-01", "collected_at": "2026-11-12T00:00:00Z", "repos": ["o/a"], "complete": True, "max_pages": None, "skip_users": False}
        (Path(d) / "meta.json").write_text(json.dumps({**base, **meta}))

    def test_reuse_only_when_recent_complete_and_same_repos(self):
        import tempfile
        from datetime import datetime, timezone
        now = datetime(2026, 11, 12, 20, 0, tzinfo=timezone.utc)          # 20h after collection
        with tempfile.TemporaryDirectory() as d:
            self._out(d)
            self.assertEqual(collect.fresh_cache(d, ["o/a"], "2025-01-01", 24, now), "2026-11-12T00:00:00Z")
            self.assertIsNone(collect.fresh_cache(d, ["o/a"], "2025-01-01", 12, now))                   # too old
            self.assertIsNone(collect.fresh_cache(d, ["o/a", "o/b"], "2025-01-01", 24, now))            # repo list changed
            self.assertIsNone(collect.fresh_cache(d, ["o/a"], "2024-01-01", 24, now))                   # different start
            self._out(d, complete=False)
            self.assertIsNone(collect.fresh_cache(d, ["o/a"], "2025-01-01", 24, now))                   # interrupted run
            self._out(d, max_pages=1)
            self.assertIsNone(collect.fresh_cache(d, ["o/a"], "2025-01-01", 24, now))                   # smoke test data
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(collect.fresh_cache(d, ["o/a"], "2025-01-01", 24, now))                   # nothing collected yet


class IncrementalTest(unittest.TestCase):
    NOW = None

    def setUp(self):
        from datetime import datetime, timezone
        self.now = datetime(2026, 11, 12, 12, 0, tzinfo=timezone.utc)

    def test_watermark_rules(self):
        st = {"start": "2025-01-01", "collected_at": "2026-11-12T00:00:00Z", "full_at": "2026-11-10T00:00:00Z"}
        self.assertEqual(collect.watermark(st, "2025-01-01", self.now, 7), "2026-11-11T23:00:00Z")   # one hour of overlap
        self.assertIsNone(collect.watermark(None, "2025-01-01", self.now, 7))                         # never collected
        self.assertIsNone(collect.watermark(st, "2024-01-01", self.now, 7))                           # different start
        self.assertIsNone(collect.watermark({**st, "full_at": "2026-11-01T00:00:00Z"}, "2025-01-01", self.now, 7))  # weekly full refresh due
        self.assertIsNone(collect.watermark({"start": "2025-01-01"}, "2025-01-01", self.now, 7))      # incomplete state

    def test_state_saved_before_start_was_named_is_fetched_in_full_once(self):
        old = {"since": "2025-01-01", "collected_at": "2026-11-12T00:00:00Z", "full_at": "2026-11-10T00:00:00Z"}
        self.assertIsNone(collect.watermark(old, "2025-01-01", self.now, 7))

    def test_merge_replaces_matching_items_and_keeps_the_rest(self):
        old = [{"n": 1, "state": "open"}, {"n": 2, "state": "open"}]
        new = [{"n": 1, "state": "merged"}, {"n": 3, "state": "open"}]
        out = collect.merge(old, new, lambda x: x["n"])
        self.assertEqual(sorted((x["n"], x["state"]) for x in out), [(1, "merged"), (2, "open"), (3, "open")])

    def test_incremental_fetch_asks_only_for_changes_and_merges(self):
        calls = []
        pr = lambda n, created, updated, **kw: {"number": n, "title": "t", "html_url": "u", "user": {"login": "a"}, "created_at": created,
                                                 "updated_at": updated, "merged_at": kw.get("merged"), "state": kw.get("state", "open")}

        def fake_paginate(path, token, params="", max_pages=None, stop=None):
            calls.append((path.rsplit("/", 1)[-1], params))
            feed = {"commits": [{"sha": "b", "commit": {"author": {"name": "n", "email": "e", "date": "2026-11-12T09:00:00Z"}, "message": ""}, "author": {"login": "a"}}],
                    "pulls": [pr(1, "2026-11-01T00:00:00Z", "2026-11-12T08:00:00Z", merged="2026-11-12T08:00:00Z", state="closed"),   # changed: merged
                              pr(2, "2026-11-12T07:00:00Z", "2026-11-12T07:00:00Z"),                                                   # new
                              pr(9, "2026-10-01T00:00:00Z", "2026-11-05T00:00:00Z")],                                                  # untouched: stops here
                    "issues": [], "comments": [{"id": 5, "user": {"login": "b"}, "created_at": "2026-11-12T10:00:00Z", "html_url": "x/pull/2#issuecomment-5",
                                                 "issue_url": "api/issues/2"}]}[path.rsplit("/", 1)[-1] if path.endswith(("commits", "pulls", "issues")) else "comments"]
            for item in feed:
                if stop and stop(item):
                    return
                yield item

        old = {"commits": [{"sha": "a", "login": "a", "name": "n", "email": "e", "date": "2026-10-01T00:00:00Z", "signoffs": []}],
               "prs": [{"number": 1, "title": "t", "url": "u", "login": "a", "created_at": "2026-11-01T00:00:00Z", "merged_at": None, "state": "open", "author_association": None}],
               "issues": [], "comments": []}
        real = collect.paginate
        collect.paginate = fake_paginate
        try:
            out = collect.collect_repo("o/r", None, "2025-01-01", "2026-11-12T06:00:00Z", old)
        finally:
            collect.paginate = real
        self.assertEqual(sorted(c["sha"] for c in out["commits"]), ["a", "b"])                           # old commit kept, new one added
        self.assertEqual(sorted((p["number"], p["state"]) for p in out["prs"]), [(1, "closed"), (2, "open")])  # #1 refreshed, #2 added, #9 never read
        self.assertEqual([c["target"] for c in out["comments"]], ["pr"])
        self.assertTrue(all("since=2026-11-12T06:00:00Z" in params for kind, params in calls if kind in ("issues", "comments")))
        self.assertEqual([k for k, params in calls if k == "commits"], ["commits", "commits"])  # the repo feed, and the open PR #2's own (the merged #1 needs none)


class SchemaDocTest(unittest.TestCase):
    """docs/schema.md names every field of data.json, so an agent that reads it does not meet one it was not told about."""

    def test_every_field_the_aggregate_writes_is_in_the_schema_doc(self):
        doc = (ROOT / "docs" / "schema.md").read_text()
        out = OptOutTest("_out")._out([])
        self.assertEqual(out["schema_version"], aggregate.SCHEMA_VERSION)
        missing = [k for k in out if f"`{k}`" not in doc]
        for part in ("contributors", "companies", "repos", "totals", "activity"):
            row = out[part][0] if isinstance(out[part], list) and out[part] else out[part]
            missing += [f"{part}.{k}" for k in row if isinstance(row, dict) and f"`{k}`" not in doc]
        self.assertEqual(missing, [])


class PrCommitsTest(unittest.TestCase):
    """The commits inside an unmerged PR are read for their email and sign-off, and never counted as contributions."""

    @staticmethod
    def _commit(login, email, message=""):
        return {"sha": email, "author": {"login": login}, "commit": {"author": {"name": login, "email": email, "date": "2026-10-01T00:00:00Z"}, "message": message}}

    def _collect(self, feeds, old=None, wm=None):
        paths = []

        def fake_paginate(path, token, params="", max_pages=None, stop=None):
            paths.append(path)
            feed = feeds.get(path.rsplit("/pulls/", 1)[-1] if "/pulls/" in path and path.endswith("/commits") else path.rsplit("/", 1)[-1], [])
            if isinstance(feed, Exception):
                raise feed
            yield from (x for x in feed if not (stop and stop(x)))
        real = collect.paginate
        collect.paginate = fake_paginate
        try:
            return collect.collect_repo("o/r", None, "2025-01-01", wm, old or {"commits": [], "prs": [], "issues": [], "comments": []}), paths
        finally:
            collect.paginate = real

    @staticmethod
    def _pr(number, login="a", merged=None, state="open"):
        return {"number": number, "title": "t", "html_url": "u", "user": {"login": login}, "created_at": "2026-10-01T00:00:00Z", "updated_at": "2026-10-01T00:00:00Z",
                "merged_at": merged, "state": state}

    def test_only_the_authors_own_commits_of_an_unmerged_pr_are_kept(self):
        out, paths = self._collect({"pulls": [self._pr(1), self._pr(2, merged="2026-10-02T00:00:00Z", state="closed")],
                                    "1/commits": [self._commit("a", "a@redhat.com", "x\n\nSigned-off-by: A <a@work.example>"), self._commit("b", "b@nvidia.com")]})
        by = {p["number"]: p for p in out["prs"]}
        self.assertEqual([(c["email"], c["signoffs"]) for c in by[1]["pr_commits"]], [("a@redhat.com", ["a@work.example"])])   # b's commit says nothing about a
        self.assertNotIn("pr_commits", by[2])                                                                                    # merged: its commits are on the default branch
        self.assertEqual([p for p in paths if p.endswith("/commits") and "/pulls/" in p], ["/repos/o/r/pulls/1/commits"])

    def test_a_pr_saved_before_this_existed_is_filled_in_and_a_read_one_is_not_read_again(self):
        old = {"commits": [], "issues": [], "comments": [], "prs": [
            {"number": 5, "title": "t", "url": "u", "login": "a", "created_at": "2025-03-01T00:00:00Z", "merged_at": None, "state": "open"},                       # no pr_commits yet
            {"number": 6, "title": "t", "url": "u", "login": "a", "created_at": "2025-03-01T00:00:00Z", "merged_at": None, "state": "open", "pr_commits": []}]}   # already read
        out, paths = self._collect({"5/commits": [self._commit("a", "a@redhat.com")]}, old=old, wm="2026-11-12T06:00:00Z")  # an incremental run: only #5 and #6 are old
        by = {p["number"]: p for p in out["prs"]}
        self.assertEqual([c["email"] for c in by[5]["pr_commits"]], ["a@redhat.com"])
        self.assertEqual([p for p in paths if "/pulls/" in p and p.endswith("/commits")], ["/repos/o/r/pulls/5/commits"])

    def test_an_unreadable_pr_is_skipped_and_tried_again_next_run(self):
        import urllib.error
        from email.message import Message
        gone = urllib.error.HTTPError("u", 404, "Not Found", Message(), None)
        out, _ = self._collect({"pulls": [self._pr(1)], "1/commits": gone})
        self.assertNotIn("pr_commits", out["prs"][0])                                      # no key: the next run reads it again

    def test_a_transport_failure_skips_the_pr_and_keeps_the_rest_of_the_repo(self):
        out, _ = self._collect({"pulls": [self._pr(1), self._pr(2)], "1/commits": TimeoutError("slow"), "2/commits": [self._commit("a", "a@redhat.com")]})
        by = {p["number"]: p for p in out["prs"]}
        self.assertNotIn("pr_commits", by[1])                                              # tried again next run
        self.assertEqual([c["email"] for c in by[2]["pr_commits"]], ["a@redhat.com"])      # the other PR and the repo are still collected

    def test_a_forbidden_pr_is_skipped_but_a_rate_limit_still_stops_the_run(self):
        import io
        import urllib.error
        from email.message import Message
        forbidden = urllib.error.HTTPError("u", 403, "Forbidden", Message(), io.BytesIO(b"{}"))
        out, _ = self._collect({"pulls": [self._pr(1), self._pr(2)], "1/commits": forbidden, "2/commits": [self._commit("a", "a@redhat.com")]})
        self.assertNotIn("pr_commits", {p["number"]: p for p in out["prs"]}[1])            # skipped, tried again next run
        with self.assertRaises(collect.RateLimited):
            self._collect({"pulls": [self._pr(1)], "1/commits": collect.RateLimited("limited")})

    def test_max_pages_caps_the_pr_commit_requests(self):
        seen = []
        real = collect.paginate
        collect.paginate = lambda path, token, params="", max_pages=None, stop=None: seen.append(max_pages) or iter([])
        try:
            collect.pr_commits("o/r", {"number": 1, "login": "a"}, None, max_pages=1)
            collect.pr_commits("o/r", {"number": 1, "login": "a"}, None, max_pages=9)
            collect.pr_commits("o/r", {"number": 1, "login": "a"}, None)
        finally:
            collect.paginate = real
        self.assertEqual(seen, [1, 3, 3])                                                  # never above the three pages the API allows

    def test_the_signal_names_the_company_but_adds_no_commit(self):
        import json
        import tempfile
        ts = "2026-10-01T00:00:00Z"
        pr = {"number": 1, "login": "walker", "title": "t", "url": "https://x/1", "state": "open", "created_at": ts, "merged_at": None, "merge_commit_sha": None,
              "pr_commits": [{"login": "walker", "name": "W", "email": "1+walker@users.noreply.github.com", "date": ts, "signoffs": ["w@nvidia.com"]}]}
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "repos.json").write_text(json.dumps([{"name": "r", "full_name": "o/r", "stargazers_count": 0, "html_url": "u"}]))
            (Path(d) / "r.json").write_text(json.dumps({"commits": [], "prs": [pr], "issues": [], "comments": []}))
            out = aggregate.aggregate(d, aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml"))
        walker = [c for c in out["contributors"] if c["login"] == "walker"][0]
        self.assertEqual((walker["company"], walker["source"]), ("NVIDIA", "signoff"))
        self.assertEqual((walker["commits"], walker["prs"]), (0, 1))                       # the PR counts; its commits are only evidence
        self.assertNotEqual(walker["name"], "W")                                           # and their author name is never taken from them


class RateLimitTest(unittest.TestCase):
    def test_wait_seconds(self):
        self.assertEqual(collect.wait_seconds({"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1100"}, now=1000), 105)
        self.assertEqual(collect.wait_seconds({"Retry-After": "30"}), 31)               # secondary limit
        self.assertIsNone(collect.wait_seconds({"X-RateLimit-Remaining": "42"}))        # a plain 403 is not a rate limit

    def _http_error(self, code, headers, message=None):
        import io
        import urllib.error
        from email.message import Message
        m = Message()
        for k, v in headers.items():
            m[k] = v
        return urllib.error.HTTPError("u", code, "x", m, io.BytesIO(f'{{"message": "{message}"}}'.encode()) if message else None)

    def _run(self, responses, max_wait=3900):
        import io
        import json
        import urllib.request
        waited = []
        it = iter(responses)

        def fake_urlopen(req, timeout=None):
            r = next(it)
            if isinstance(r, Exception):
                raise r
            return _Resp(json.dumps(r))

        class _Resp(io.StringIO):
            headers = {}
            def __enter__(self): return self
            def __exit__(self, *a): return False

        real = (urllib.request.urlopen, collect.time.sleep, collect.MAX_WAIT)
        urllib.request.urlopen, collect.time.sleep, collect.MAX_WAIT = fake_urlopen, waited.append, max_wait
        try:
            return collect.get("https://api.github.com/x", None), waited
        finally:
            urllib.request.urlopen, collect.time.sleep, collect.MAX_WAIT = real

    def test_waits_out_a_rate_limit_then_succeeds(self):
        limited = self._http_error(403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1"})
        (data, _), waited = self._run([limited, [{"ok": 1}]])
        self.assertEqual(data, [{"ok": 1}])
        self.assertEqual(len(waited), 1)

    def test_a_secondary_limit_without_retry_after_is_waited_out_with_backoff(self):
        limited = lambda: self._http_error(403, {"X-RateLimit-Remaining": "42"}, "You have exceeded a secondary rate limit")
        (data, _), waited = self._run([limited(), limited(), [{"ok": 1}]])
        self.assertEqual((data, waited), ([{"ok": 1}], [60, 120]))

    def test_a_secondary_limit_that_does_not_clear_ends_in_rate_limited(self):
        with self.assertRaises(collect.RateLimited):
            self._run([self._http_error(429, {}) for _ in range(5)])

    def test_a_permission_403_is_not_waited_out(self):
        import urllib.error
        waited = []
        with self.assertRaises(urllib.error.HTTPError):
            _, waited = self._run([self._http_error(403, {"X-RateLimit-Remaining": "42"}, "Resource not accessible by integration")])
        self.assertEqual(waited, [])

    def test_gives_up_when_the_reset_is_too_far_away(self):
        limited = self._http_error(403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "9999999999"})
        with self.assertRaises(collect.RateLimited):
            self._run([limited], max_wait=60)


class ProfileCapTest(unittest.TestCase):
    def test_most_active_missing_first_and_capped(self):
        from datetime import datetime, timezone
        now = datetime(2026, 11, 12, tzinfo=timezone.utc)
        users = {"old": {"orgs": [], "company": "Acme", "email": None, "fetched_at": "2026-01-01T00:00:00Z"},      # stale
                 "fresh": {"orgs": [], "company": "Acme", "email": None, "fetched_at": "2026-11-10T00:00:00Z"}}    # recent: skipped
        counts = {"small": 1, "big": 50, "old": 99, "fresh": 99, "ci[bot]": 99}
        todo, deferred = collect.profiles_to_fetch(users, counts, now, 2)
        self.assertEqual(todo, ["big", "small"])      # missing before stale, busiest first; bots and fresh profiles skipped
        self.assertEqual(deferred, 1)                 # "old" waits for the next run


    def test_profiles_without_a_company_are_looked_up_again_sooner(self):
        from datetime import datetime, timezone
        now = datetime(2026, 11, 18, tzinfo=timezone.utc)
        users = {"no_company_week_old": {"orgs": [], "company": None, "email": None, "fetched_at": "2026-11-10T00:00:00Z"},
                 "no_company_new": {"orgs": [], "company": None, "email": None, "fetched_at": "2026-11-16T00:00:00Z"},
                 "company_week_old": {"orgs": [], "company": "Acme", "email": None, "fetched_at": "2026-11-10T00:00:00Z"},
                 "no_email_field": {"orgs": [], "company": None, "fetched_at": "2026-11-17T00:00:00Z"},  # saved before the email was kept
                 "company_no_email_field": {"orgs": [], "company": "Acme", "fetched_at": "2026-11-17T00:00:00Z"}}  # same, but with a company
        counts = {k: 1 for k in users}
        todo, _ = collect.profiles_to_fetch(users, counts, now, 10)
        self.assertEqual(sorted(todo), ["company_no_email_field", "no_company_week_old", "no_email_field"])  # "email": None is not a missing key


class ProfileEmailTest(unittest.TestCase):
    def setUp(self):
        self.cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")

    def test_a_company_email_on_the_profile_names_the_company(self):
        p = {"emails": {}, "signoffs": {}}
        self.assertEqual(aggregate.resolve_company("x", p, {"email": "x@nvidia.com"}, self.cfg), ("NVIDIA", "profile_email"))
        self.assertEqual(aggregate.resolve_company("x", p, {"email": "x@nvidia.com", "company": "Acme"}, self.cfg), ("NVIDIA", "profile_email"))
        self.assertEqual(aggregate.resolve_company("x", p, {"email": "x@suse.com"}, self.cfg), ("SUSE", "profile_email"))
        self.assertEqual(aggregate.resolve_company("x", p, {"email": "x@gmail.com", "company": "Acme"}, self.cfg), ("Acme", "profile"))  # a personal address names nobody; the profile text still can
        self.assertEqual(aggregate.resolve_company("x", {"emails": {"x@redhat.com": "2026-01-01"}, "signoffs": {}}, {"email": "x@suse.com"}, self.cfg), ("Red Hat", "email"))  # a commit email wins

    def test_fetch_user_reads_only_the_profile(self):
        calls = []
        def fake_get(url, token):
            calls.append(url)
            return ({"name": "A", "company": "Acme", "email": "A@Acme.com", "avatar_url": None, "location": None} if url.endswith("/users/a") else [{"login": "acme"}]), {}
        with mock.patch.object(collect, "get", fake_get):
            u = collect.fetch_user("a", "t")
        self.assertEqual(u["email"], "a@acme.com")
        self.assertEqual(u["orgs"], ["acme"])
        self.assertNotIn("event_emails", u)
        self.assertFalse(any("events" in c for c in calls))  # no call for pushes in other repos

    def test_drop_event_emails_cleans_the_cache(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "users.json"
            self.assertIsNone(collect.drop_event_emails(f))  # no cache yet: nothing to do
            f.write_text(json.dumps({"a": {"orgs": [], "event_emails": ["a@x.com"]}, "b": {"orgs": []}}))
            collect.drop_event_emails(f)
            self.assertEqual(json.loads(f.read_text()), {"a": {"orgs": []}, "b": {"orgs": []}})
            before = f.stat().st_mtime_ns
            collect.drop_event_emails(f)
            self.assertEqual(f.stat().st_mtime_ns, before)  # a clean cache is not rewritten

    def test_profile_email_names_the_company(self):
        p = {"emails": {}, "signoffs": {}}
        profile = {"email": "x@nutanix.com"}
        self.assertEqual(aggregate.resolve_company("x", p, profile, self.cfg), ("Nutanix", "profile_email"))  # the profile email does
        self.assertEqual(aggregate.resolve_company("x", p, {**profile, "company": "Elsewhere"}, self.cfg), ("Nutanix", "profile_email"))  # and beats the profile text
        self.assertEqual(aggregate.resolve_company("x", {"emails": {"x@suse.com": "2026-01-01"}, "signoffs": {}}, profile, self.cfg), ("SUSE", "email"))
        self.assertEqual(aggregate.resolve_company("x", {"emails": {"x@suse.com": ""}, "signoffs": {}}, {"email": "x@nutanix.com"}, self.cfg), ("SUSE", "email"))


class UnknownRepoTest(unittest.TestCase):
    def test_unknown_repo_name_is_an_error_not_an_empty_run(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as cm:
                collect.main(["--out", d, "--repos", "not-a-real-repo"])
            self.assertIn("not-a-real-repo", str(cm.exception))


class PulseTest(unittest.TestCase):
    """tools/pulse.js uses the dashboard's calculation (site/stats.js); check it against the Python aggregator's totals."""

    def test_pulse_numbers_match_the_aggregator(self):
        import json
        import shutil
        import subprocess
        import tempfile
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml"))
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "data.json").write_text(json.dumps(out))
            subprocess.run(["node", str(ROOT / "tools" / "pulse.js"), str(Path(d) / "data.json"), d], check=True, capture_output=True)
            pulse = json.loads((Path(d) / "pulse.json").read_text())
            svg = (Path(d) / "pulse.svg").read_text()
            subprocess.run(["node", str(ROOT / "tools" / "pulse.js"), str(Path(d) / "data.json"), d, "--window", "all"], check=True, capture_output=True)
            svg_all = (Path(d) / "pulse.svg").read_text()
        k, t = pulse["windows"]["all"], out["totals"]
        self.assertEqual(k["contributors"]["total"], t["contributors"])
        self.assertEqual(k["contributors"]["external"], t["external_contributors"])  # external = a company other than NVIDIA identified
        self.assertEqual(k["contributors"]["nvidia"] + k["contributors"]["external"] + k["contributors"]["unaffiliated"], t["contributors"])
        self.assertEqual(k["external_companies"], t["external_companies"])
        self.assertEqual(k["merged_prs"]["total"], sum(c["merged_prs"] for c in out["contributors"]))
        self.assertEqual(sum(x["total"] for x in k["tiers"]), t["contributors"])        # every contributor is in a tier, commit-only people included
        self.assertGreaterEqual(k["tiers"][0]["min"], 0)
        self.assertEqual(set(pulse["windows"]), {"all", "last_7_days", "last_30_days"})
        self.assertTrue(svg.startswith("<svg") and "DSX OS DevStats" in svg)
        self.assertIn("Last 30 days:", svg)   # the default window
        self.assertIn("All time:", svg_all)
        self.assertIn("Top external companies", svg_all)
        self.assertIn("new contributors", svg)                                        # the card shows who is new and the health strip
        self.assertIn("bus factor", svg)
        self.assertNotIn("Contributor tiers", svg)                                    # the tiers are on the page and in pulse.json, not on the card
        nc = k["new_contributors"]
        self.assertEqual(nc["nvidia"] + nc["external"] + nc["unaffiliated"], nc["total"])
        self.assertIsNone(nc["previous"])                                             # nothing precedes all time
        self.assertGreaterEqual(k["bus_factor"], 1)
        self.assertIsNone(pulse["windows"]["all"]["previous"])                       # nothing precedes all time
        top = pulse["windows"]["all"]["top_external_companies"]
        self.assertEqual(len(top), 2)                                                 # SUSE, Red Hat in the fixtures
        self.assertEqual([c["contributions"] for c in top], sorted((c["contributions"] for c in top), reverse=True))
        self.assertEqual(sum(k["types"].values()), k["contributions"]["total"])  # the four types add up to the contribution total


class MergedAndTiersTest(unittest.TestCase):
    def setUp(self):
        self.out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml"))

    def test_merged_prs_are_listed_by_merge_day(self):
        merged = self.out["activity"]["merged"]
        self.assertEqual(sum(n for *_, n in merged), sum(c["merged_prs"] for c in self.out["contributors"]))
        self.assertTrue(all(len(day) == 10 for _, _, day, _ in merged))             # a day, not a timestamp
        self.assertTrue(all(len(ts) == 16 for _, _, ts in self.out["activity"]["merged_recent"]))

    def test_tiers_default_and_validation(self):
        self.assertEqual([(t["name"], t["min"], t["max"]) for t in self.out["tiers"]], [("Drive-by", 1, 2), ("Regular", 3, 10), ("Core", 11, None)])
        self.assertEqual(aggregate.load_tiers(ROOT / "config" / "metrics.yml"), self.out["tiers"])
        with self.assertRaises(SystemExit):
            aggregate.build_tiers([{"name": "a", "max": 5}, {"name": "b", "max": 3}, {"name": "c"}])   # not ascending
        with self.assertRaises(SystemExit):
            aggregate.build_tiers([{"name": "a", "max": 5}])                                          # last tier needs no max


class PercentLabelTest(unittest.TestCase):
    def test_a_small_nonzero_share_is_not_shown_as_zero(self):
        import json
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        js = "const S = require(process.argv[1]); console.log(JSON.stringify([[9, 2156], [0, 50], [50, 50], [1999, 2000], [1, 3]].map(a => S.pctLabel(...a))))"
        out = subprocess.run(["node", "-e", js, str(ROOT / "site" / "stats.js")], check=True, capture_output=True, text=True).stdout
        self.assertEqual(json.loads(out), ["<1%", "0%", "100%", ">99%", "33%"])


class ExcludedAccountsTest(unittest.TestCase):
    def test_excluded_accounts_are_listed_with_their_kind_and_counts(self):
        cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg)
        by = {e["login"]: e for e in out["excluded"]}
        self.assertEqual({"dependabot[bot]", "renovate[bot]"} & set(by), {"dependabot[bot]", "renovate[bot]"})
        self.assertTrue(all(e["kind"] == "bot" for e in by.values()))
        self.assertTrue(all(c["login"] not in by for c in out["contributors"]))     # excluded accounts are not contributors
        self.assertEqual(aggregate.excluded_kind("circleci-runai", cfg), "service account")
        self.assertEqual(aggregate.excluded_kind("ghost", cfg), "deleted account")
        for robot in ("k8s-ci-robot", "K8s-Triage-Robot", "k8s-infra-cherrypick-robot", "nvidia-ci-cd", "kaipilotbot", "codecov-commenter", "svcrenovate-bot", "dpf-release", "runai-infra-team", "svcrunai-triage", "psap-ci-robot"):  # automation is not a company or a person
            self.assertEqual(aggregate.excluded_kind(robot, cfg), "service account", robot)
        for author in ("NVCF OSS Bot", "burn_bot", "svc-cloud-orch-ci", "nvidia-ci-cd", "dpf-release-bot", "Renovate Bot"):  # commit authors with no login are matched by name
            self.assertTrue(aggregate.is_bot(None, author, cfg), author)
        self.assertFalse(aggregate.is_bot(None, "Ebot Ndip-Agbor", cfg))                  # a person whose name only contains "bot"
        self.assertFalse(aggregate.is_bot("ndipebot", "Ebot Ndip-Agbor", cfg))            # ...and so is the login, with 1,076 contributions
        self.assertFalse(aggregate.is_bot("sysbot", "Bao Nguyen", cfg))                   # another person whose login ends in "bot"
        self.assertEqual(aggregate.excluded_kind("invalid-email-address", cfg), "unlinked email")  # not a deleted account: an email GitHub could not link
        self.assertTrue(aggregate.is_bot("circleci-runai", None, cfg) and aggregate.is_bot("ghost", None, cfg))


class OptOutTest(unittest.TestCase):
    """A person who opted out is not read at all: nothing of theirs is counted, listed or published."""

    def _out(self, opt_out):
        import json
        import tempfile
        ts = "2026-10-01T00:00:00Z"
        commit = lambda sha, login, name, email: {"sha": sha, "login": login, "name": name, "email": email, "date": ts, "signoffs": [], "pr": False, "merge": False}
        prs = [{"number": 1, "login": "Leaver", "title": "Leaver PR", "url": "https://x/1", "state": "closed", "created_at": ts, "merged_at": "2026-10-02T00:00:00Z", "merge_commit_sha": None},
               {"number": 2, "login": "stayer", "title": "Stayer PR", "url": "https://x/2", "state": "open", "created_at": ts, "merged_at": None, "merge_commit_sha": None}]
        comments = [{"target": "pr", "number": 2, "login": "leaver", "created_at": "2026-10-01T01:00:00Z"},   # the first reply to Stayer's PR
                    {"target": "pr", "number": 2, "login": "other", "created_at": "2026-10-01T05:00:00Z"},
                    {"target": "pr", "number": 1, "login": "other", "created_at": "2026-10-01T05:00:00Z"}]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "repos.json").write_text(json.dumps([{"name": "r", "full_name": "o/r", "stargazers_count": 0, "html_url": "u"}]))
            (Path(d) / "r.json").write_text(json.dumps({"commits": [commit("a", "leaver", "Lea Ver", "lea@nvidia.com"), commit("b", "stayer", "S", "s@example.org")],
                                                         "prs": prs, "issues": [{"number": 3, "login": "LEAVER", "created_at": ts}], "comments": comments}))
            (Path(d) / "users.json").write_text(json.dumps({"leaver": {"name": "Lea Ver", "company": "NVIDIA", "email": "lea@nvidia.com"}}))
            cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
            cfg["opt_out"] = {x.lower() for x in opt_out}
            return aggregate.aggregate(d, cfg)

    def test_an_opted_out_login_is_in_no_number_and_no_file(self):
        import json
        out = self._out(["Leaver"])                                    # capitalisation does not matter
        self.assertEqual(sorted(c["login"] for c in out["contributors"]), ["other", "stayer"])
        self.assertEqual(out["totals"]["contributors"], 2)
        self.assertEqual(out["opted_out"], 1)
        self.assertEqual(out["activity"]["merged"], [])                                                      # their merged PR is gone
        self.assertEqual([p for p in out["prs"]["rows"] if p[-1] == 1], [])                                   # and so is their PR
        text = json.dumps(out).lower()
        for needle in ("leaver", "lea ver", "lea@nvidia.com"):
            self.assertNotIn(needle, text)                             # not a name, a login, a PR title or an email, anywhere
        self.assertEqual(out["excluded"], [])                          # opted-out people are not listed like bots

    def test_their_comment_is_not_the_first_reply_to_someone_elses_pr(self):
        stayer = [r for r in self._out(["leaver"])["prs"]["rows"] if r[-1] == 2][0]
        self.assertEqual(stayer[5], 300)                               # the reply at 05:00 by `other`, not the one at 01:00 by the person who left

    def test_without_an_opt_out_everyone_is_counted(self):
        out = self._out([])
        self.assertEqual(out["opted_out"], 0)
        self.assertIn("leaver", {c["login"] for c in out["contributors"]})

    def test_the_list_must_be_logins_as_text(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "a.yml"
            cfg.write_text((ROOT / "tests" / "fixtures" / "affiliations.yml").read_text() + "\nopt_out:\n  - 0123\n")
            with self.assertRaises(SystemExit):
                aggregate.load_cfg(cfg)


class DirectCommitTest(unittest.TestCase):
    """A commit counts as a contribution only if it is not the same work as a PR."""

    def _aggregate(self, commits, prs):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "repos.json").write_text(json.dumps([{"name": "r", "full_name": "o/r", "stargazers_count": 0, "html_url": "u"}]))
            (Path(d) / "r.json").write_text(json.dumps({"commits": commits, "prs": prs, "issues": [], "comments": []}))
            return aggregate.aggregate(d, aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml"))

    def test_only_direct_commits_count(self):
        c = lambda sha, **kw: {"sha": sha, "login": "dev", "name": "Dev", "email": "d@example.org", "date": "2026-10-01T00:00:00Z", "signoffs": [], **kw}
        out = self._aggregate(
            [c("a", pr=True, merge=False),                  # squash commit "Title (#1)"
             c("b", pr=False, merge=True),                  # a merge commit
             c("c", pr=False, merge=False),                 # the commit a merged PR produced (matched by its sha)
             c("d", pr=False, merge=False),                 # direct
             c("e")],                                       # collected before the flags existed: counts nothing
            [{"number": 1, "login": "other", "created_at": "2026-10-01T00:00:00Z", "merged_at": "2026-10-02T00:00:00Z", "merge_commit_sha": "c"}])
        by = {x["login"]: x for x in out["contributors"]}
        self.assertEqual(by["dev"]["commits"], 1)
        self.assertEqual(by["dev"]["contributions"], 1)
        self.assertEqual(by["other"]["contributions"], 1)       # the PR itself

    def test_an_excluded_author_known_only_by_name_is_not_a_github_login(self):
        c = lambda sha, login, name: {"sha": sha, "login": login, "name": name, "email": "x@example.org", "date": "2026-10-01T00:00:00Z", "signoffs": [], "pr": False, "merge": False}
        out = self._aggregate([c("a", None, "Renovate Bot"), c("b", "dependabot[bot]", "dependabot[bot]")], [])
        by = {e["login"]: e for e in out["excluded"]}
        self.assertIs(by["Renovate Bot"]["is_login"], False)   # the page shows the name as text, not a link to github.com/Renovate Bot
        self.assertIs(by["dependabot[bot]"]["is_login"], True)

    def test_commits_of_prs_still_help_to_find_the_company(self):
        c = {"sha": "a", "login": "dev", "name": "Dev", "email": "d@suse.com", "date": "2026-10-01T00:00:00Z", "signoffs": [], "pr": True, "merge": False}
        out = self._aggregate([c], [{"number": 1, "login": "dev", "created_at": "2026-10-01T00:00:00Z", "merged_at": None, "merge_commit_sha": None}])
        self.assertEqual({x["login"]: x["company"] for x in out["contributors"]}["dev"], "SUSE")

    def test_someone_with_only_commits_of_prs_is_not_a_contributor(self):
        c = {"sha": "a", "login": "ghosted", "name": "G", "email": "g@example.org", "date": "2026-10-01T00:00:00Z", "signoffs": [], "pr": True, "merge": False}
        self.assertEqual(self._aggregate([c], [])["contributors"], [])


class CommitFlagTest(unittest.TestCase):
    def test_pr_commits_and_merge_commits_are_flagged(self):
        mk = lambda msg, parents=1: {"sha": "s", "commit": {"author": {"name": "n", "email": "e", "date": "d"}, "message": msg}, "author": {"login": "a"}, "parents": [{}] * parents}
        flag = lambda c: (collect.slim_commit(c)["pr"], collect.slim_commit(c)["merge"])
        self.assertEqual(flag(mk("Fix the thing (#123)\n\nbody")), (True, False))        # squash commit
        self.assertEqual(flag(mk("Merge pull request #7 from a/b", 2)), (True, True))      # merge commit of a PR
        self.assertEqual(flag(mk("Merge branch 'main' into feature", 2)), (False, True))   # any other merge commit
        self.assertEqual(flag(mk("Fix typo")), (False, False))                             # direct
        self.assertEqual(flag(mk("Mention issue (#5) in docs")), (False, False))           # "(#5)" not at the end of the title


class PrTimelineTest(unittest.TestCase):
    def build(self, prs, comments):
        import json
        import tempfile
        cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            (raw / "repos.json").write_text(json.dumps([{"name": "r", "full_name": "o/r", "stargazers_count": 0, "html_url": "u"}]), encoding="utf-8")
            (raw / "r.json").write_text(json.dumps({"commits": [], "issues": [], "prs": prs, "comments": comments}), encoding="utf-8")
            return aggregate.aggregate(raw, cfg)

    @staticmethod
    def pr(number, login, created, state="open", merged=None, title="t"):
        return {"number": number, "login": login, "created_at": created, "state": state, "merged_at": merged, "title": title, "url": f"https://x/{number}", "merge_commit_sha": None}

    @staticmethod
    def comment(number, login, created, cid):
        return {"id": cid, "login": login, "created_at": created, "number": number, "target": "pr", "url": f"https://x/pull/{number}"}

    def test_first_reply_merge_time_and_state(self):
        out = self.build(
            [self.pr(1, "alice", "2026-10-01T00:00:00Z", "closed", "2026-10-03T00:00:00Z"),   # merged after 2 days
             self.pr(2, "alice", "2026-10-02T00:00:00Z", "closed"),                           # closed without a merge
             self.pr(3, "bob", "2026-10-03T12:00:00Z", title="Fix the thing")],               # still open, never answered
            [self.comment(1, "alice", "2026-10-01T01:00:00Z", 1),         # the author's own comment is not a reply
             self.comment(1, "dependabot[bot]", "2026-10-01T02:00:00Z", 2),  # nor is a bot's
             self.comment(1, "carol", "2026-10-01T06:30:00Z", 3),         # the first reply: 6.5 hours in
             self.comment(1, "dave", "2026-10-02T00:00:00Z", 4),
             self.comment(2, "carol", "2026-10-02T00:10:00Z", 5)])
        prs, who = out["prs"], {c["id"]: i for i, c in enumerate(out["contributors"])}
        self.assertEqual(prs["base"], "2026-10-01T00:00:00Z")
        rows = {r[2]: r for r in prs["rows"]}
        self.assertEqual(rows[0][1:], [0, 0, 1, 2880, 390, 1])                 # merged: repo 0, opened at minute 0, merged after 2 days, replied after 390 minutes, PR 1
        self.assertEqual(rows[1440][3:], [2, -1, 10, 2])                       # closed without a merge, replied after 10 minutes, PR 2
        self.assertEqual(rows[2 * 1440 + 720][3:], [0, -1, -1, 3])             # open, no reply, PR 3 (its title is in "open")
        self.assertEqual({r[0] for r in prs["rows"]}, {who["alice"], who["bob"]})
        self.assertEqual(prs["open"], [[0, 3, "Fix the thing", "https://x/3"]])

    def test_bot_prs_are_left_out_and_no_prs_is_empty(self):
        out = self.build([self.pr(1, "renovate[bot]", "2026-10-01T00:00:00Z")], [])
        self.assertEqual(out["prs"], {"base": None, "rows": [], "open": []})


class CountryTest(unittest.TestCase):
    def setUp(self):
        import locations
        self.cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
        self.loc = locations.load_locations(ROOT / "config" / "locations.yml")
        self.raw = ROOT / "tests" / "fixtures" / "raw"

    def test_contributors_get_a_country_and_only_the_country(self):
        import json
        out = aggregate.aggregate(self.raw, self.cfg, locations=self.loc)
        by = {c["login"]: c for c in out["contributors"]}
        self.assertEqual(by["profile-dev"]["country"], "India")   # "Pune, IN"
        self.assertIsNone(by["org-dev"]["country"])               # "Remote" names no country
        self.assertIsNone(by["nobody"]["country"])                # no location saved at all
        self.assertNotIn("Pune", json.dumps(out))                 # the text of a profile never reaches the data
        self.assertNotIn("location", {k for c in out["contributors"] for k in c})

    def test_without_the_config_there_is_no_country_field(self):
        out = aggregate.aggregate(self.raw, self.cfg)
        self.assertFalse(any("country" in c for c in out["contributors"]))


class LocationLookupTest(unittest.TestCase):
    def test_only_saved_profiles_without_a_location_are_looked_up_most_active_first(self):
        users = {"a": {"orgs": []}, "b": {"orgs": [], "location": None}, "c": {"orgs": []}, "d": {"orgs": []}, "bot[bot]": {"orgs": []}}
        counts = {"a": 5, "b": 99, "c": 50, "d": 1, "bot[bot]": 99, "new": 99}   # b has one (empty), new has no profile yet: a full lookup covers it
        todo, deferred = collect.locations_to_fetch(users, counts, 2)
        self.assertEqual(todo, ["c", "a"])
        self.assertEqual(deferred, 1)

    def test_a_profile_without_a_location_or_gone_is_none(self):
        import urllib.error
        real = collect.get
        try:
            collect.get = lambda url, token: ({"login": "x", "location": ""}, None)
            self.assertIsNone(collect.fetch_location("x", "t"))
            collect.get = lambda url, token: ({"login": "x", "location": "Pune, India"}, None)
            self.assertEqual(collect.fetch_location("x", "t"), "Pune, India")

            def gone(url, token):
                raise urllib.error.HTTPError(url, 404, "gone", {}, None)
            collect.get = gone
            self.assertIsNone(collect.fetch_location("x", "t"))
        finally:
            collect.get = real


class GroupsTest(unittest.TestCase):
    def load(self, text):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "repos.yml"
            p.write_text(text, encoding="utf-8")
            return aggregate.load_groups(p)

    def test_every_tracked_repo_is_in_exactly_one_group(self):
        # load_groups stops on a repo in two groups, an unknown repo or one left out, so loading is the check
        groups = aggregate.load_groups(ROOT / "config" / "repos.yml")
        placed = [r for _, repos in groups for r in repos]
        self.assertEqual(sorted(placed, key=str.lower), sorted(collect.load_repos(), key=str.lower))

    def test_groups_keep_their_order(self):
        groups = self.load("repos: [o/a, o/b]\ngroups:\n  - {name: Second, repos: [o/b]}\n  - {name: First, repos: [o/a]}\n")
        self.assertEqual([n for n, _ in groups], ["Second", "First"])

    def test_bad_groups_stop_the_run(self):
        with self.assertRaisesRegex(SystemExit, "not in `repos`"):
            self.load("repos: [o/a]\ngroups:\n  - {name: G, repos: [o/a, o/typo]}\n")
        with self.assertRaisesRegex(SystemExit, "both 'G' and 'H'"):
            self.load("repos: [o/a]\ngroups:\n  - {name: G, repos: [o/a]}\n  - {name: H, repos: [o/a]}\n")
        with self.assertRaisesRegex(SystemExit, "two groups named 'g'"):
            self.load("repos: [o/a, o/b]\ngroups:\n  - {name: G, repos: [o/a]}\n  - {name: g, repos: [o/b]}\n")
        with self.assertRaisesRegex(SystemExit, "not in any group: o/b"):
            self.load("repos: [o/a, o/b]\ngroups:\n  - {name: G, repos: [o/a]}\n")

    def test_no_groups_is_fine(self):
        self.assertEqual(self.load("repos: [o/a]\n"), [])

    def test_names_match_without_regard_to_case(self):
        self.assertEqual(self.load("repos: [Org/Repo]\ngroups:\n  - {name: G, repos: [org/repo]}\n"), [("G", ["org/repo"])])

    def test_aggregate_lists_groups_and_marks_each_repo(self):
        cfg = aggregate.load_cfg(ROOT / "tests" / "fixtures" / "affiliations.yml")
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg, groups=[("Empty", ["o/other"]), ("Demo", ["o/demo"])])
        self.assertEqual(out["groups"], [{"name": "Ungrouped", "repos": ["demo"]}])  # the fixture repo has no full name, so it matches neither
        self.assertEqual(out["repos"][0]["group"], "Ungrouped")
        import json, shutil, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw"
            shutil.copytree(ROOT / "tests" / "fixtures" / "raw", raw)
            repos = json.loads((raw / "repos.json").read_text(encoding="utf-8"))
            repos[0]["full_name"] = "O/Demo"  # the config spells it differently: matching is by lower case
            (raw / "repos.json").write_text(json.dumps(repos), encoding="utf-8")
            named = aggregate.aggregate(raw, cfg, groups=[("Empty", ["o/other"]), ("Demo", ["o/demo"])])
        self.assertEqual(named["groups"], [{"name": "Demo", "repos": ["demo"]}])  # the empty group is dropped
        self.assertEqual(named["repos"][0]["group"], "Demo")
        plain = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", cfg)
        self.assertEqual(plain["groups"], [])
        self.assertIsNone(plain["repos"][0]["group"])
