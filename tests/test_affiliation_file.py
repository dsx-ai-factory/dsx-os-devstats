# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "collector"))
import affiliation_file as af  # noqa: E402
import aggregate  # noqa: E402

SAMPLE = """# comment
alice*: alice!old.com, alice@new.com
\tIntel until 2023-03-01
\tNVIDIA from 2023-03-01
bob: bob@x.org
\tIndependent until 2020-01-01
\tAcme Made from Scratch Ltd from 2020-01-01
carol
\tRed Hat
"""


class ParseTest(unittest.TestCase):
    def setUp(self):
        self.entries = {e["login"]: e for e in af.parse(SAMPLE)}

    def test_entries_emails_and_periods(self):
        a = self.entries["alice"]  # the * gitdm adds to merged entries is dropped
        self.assertEqual(a["emails"], ["alice@old.com", "alice@new.com"])
        self.assertEqual(a["periods"], [{"company": "Intel", "start": None, "end": "2023-03-01"}, {"company": "NVIDIA", "start": "2023-03-01", "end": None}])
        self.assertEqual(self.entries["bob"]["periods"][1]["company"], "Acme Made from Scratch Ltd")  # "from" inside a name is not a date
        self.assertEqual(self.entries["carol"]["periods"], [{"company": "Red Hat", "start": None, "end": None}])

    def test_company_on_a_date_and_today(self):
        p = self.entries["alice"]["periods"]
        self.assertEqual(af.company_on(p, "2022-12-31"), "Intel")
        self.assertEqual(af.company_on(p, "2023-03-01"), "NVIDIA")  # `until` is exclusive, `from` inclusive
        self.assertEqual(af.current_company(p, "2026-01-01"), "NVIDIA")
        b = self.entries["bob"]["periods"]
        self.assertIsNone(af.company_on(b, "2019-06-01"))  # Independent is no employer
        self.assertEqual(af.current_company([{"company": "Intel", "start": None, "end": "2020-01-01"}], "2026-01-01"), "Intel")  # left, no later line: last employer
        gap = [{"company": "Intel", "start": None, "end": "2026-01-01"}, {"company": "NVIDIA", "start": "2027-01-01", "end": None}]
        self.assertEqual(af.current_company(gap, "2026-11-18"), "Intel")  # a future employer is not today's
        backwards = [{"company": "NVIDIA", "start": "2023-03-01", "end": "2024-01-01"}, {"company": "Intel", "start": None, "end": "2023-03-01"}]
        self.assertEqual(af.current_company(backwards, "2026-11-18"), "NVIDIA")  # listed newest first: still the latest start
        self.assertEqual(af.current_company(b, "2026-11-18"), "Acme Made from Scratch Ltd")
        self.assertEqual(af.current_company([{"company": "Independent", "start": "2026-01-01", "end": None}], "2026-11-18"), af.NO_EMPLOYER)

    def test_find_by_login_then_email(self):
        idx = af.Affiliations()
        idx.add(af.parse(SAMPLE))
        self.assertEqual(idx.find("ALICE")["login"], "alice")
        self.assertEqual(idx.find(None, ["Bob@X.org"])["login"], "bob")
        self.assertIsNone(idx.find("nobody", ["nobody@example.com"]))
        self.assertIsNone(idx.find("bob2", ["bob@x.org"]))  # a login that is not listed does not borrow someone else's email

    def test_load_dir_reads_every_numbered_file(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "developers_affiliations1.txt").write_text("a: a!x.com\n\tOne\n")
            (Path(d) / "developers_affiliations10.txt").write_text("b: b!x.com\n\tTwo\n")
            (Path(d) / "company_developers1.txt").write_text("ignored: x\n\tNo\n")
            idx = af.load_dir(d)
        self.assertEqual(sorted(idx.by_login), ["a", "b"])
        self.assertFalse(af.load_dir(Path(d) / "missing"))


class MappingTest(unittest.TestCase):
    def test_yaml_form_gives_the_same_entries_as_the_text_form(self):
        import yaml
        raw = yaml.safe_load("""
alice:
  emails: [Alice@Old.com]
  employers:
    - {company: Intel, until: 2023-03-01}
    - {company: NVIDIA, from: 2023-03-01}
""")
        [e] = af.from_mapping(raw)
        self.assertEqual(e, {"login": "alice", "emails": ["alice@old.com"], "periods": [
            {"company": "Intel", "start": None, "end": "2023-03-01"}, {"company": "NVIDIA", "start": "2023-03-01", "end": None}]})  # unquoted YAML dates become strings

    def test_mistakes_are_reported_by_name(self):
        for raw in ({"a": {"employers": [{"company": "X", "from": "March"}]}}, {"a": {"employers": [{"company": "X", "until": "2026-6-01"}]}}, {"a": {"emails": []}}, {"a": {"employers": [{"name": "X"}]}}, {"a": {"employers": [{"company": "X"}], "jobs": 1}}):
            with self.assertRaises(SystemExit):
                af.from_mapping(raw)


class ResolveTest(unittest.TestCase):
    def setUp(self):
        self.cfg = aggregate.load_cfg(ROOT / "config" / "affiliations.yml")
        self.cfg["today"] = "2026-06-01"
        self.cfg["dated"] = af.Affiliations(); self.cfg["dated"].add(af.parse(SAMPLE))  # the YAML form gives the same entries
        self.cfg["gitdm"] = af.Affiliations(); self.cfg["gitdm"].add(af.parse("dave: dave@x.org\n\tAmazon\n"))

    def person(self, emails=()):
        return {"emails": {e: "" for e in emails}, "signoffs": {}}

    def test_dated_entry_beats_email_and_keeps_history(self):
        p = self.person(["alice@suse.com"])
        self.assertEqual(aggregate.resolve_company("alice", p, {}, self.cfg), ("NVIDIA", "dated"))
        self.assertEqual(len(p["history"]), 2)

    def test_manual_override_beats_dated_entry_but_history_is_kept(self):
        self.cfg["login_overrides"]["alice"] = "Oracle"
        p = self.person()
        self.assertEqual(aggregate.resolve_company("alice", p, {}, self.cfg), ("Oracle", "manual"))
        self.assertEqual(len(p["history"]), 2)

    def test_independent_today_is_not_overridden_by_an_old_email(self):
        self.cfg["dated"].add(af.parse("erin: erin@x.org\n\tIntel until 2026-01-01\n\tIndependent from 2026-01-01\n"))
        self.assertEqual(aggregate.resolve_company("erin", self.person(["erin@suse.com"]), {}, self.cfg), (aggregate.UNKNOWN, "dated"))
        self.assertEqual(aggregate.resolve_company("frank", self.person(["frank@suse.com"]), {}, self.cfg), ("SUSE", "email"))  # no entry: the email still works

    def test_dated_entry_found_by_email_when_there_is_no_login(self):
        self.assertEqual(aggregate.resolve_company(None, self.person(["bob@x.org"]), {}, self.cfg)[1], "dated")

    def test_gitdm_is_the_last_resort(self):
        self.assertEqual(aggregate.resolve_company("dave", self.person(), {}, self.cfg), ("Amazon", "gitdm"))
        self.assertEqual(aggregate.resolve_company("dave", self.person(), {"company": "Acme"}, self.cfg), ("Acme", "profile"))

    def test_history_spellings_follow_the_company_name_the_page_lists(self):
        self.cfg["dated"].add(af.parse("nvdev: x@x.com\n\tAcme Inc. until 2023-03-01\n\tIntel from 2023-03-01\n"))
        self.cfg["login_overrides"]["suse-dev"] = "Acme LLC"
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", self.cfg)
        nv = next(c for c in out["contributors"] if c["login"] == "nvdev")
        self.assertEqual(nv["history"][0]["company"], "Acme LLC")

    def test_history_is_exposed_with_the_page_s_company_names(self):
        self.cfg["dated"].add(af.parse("nvdev: x@x.com\n\tIntel until 2023-03-01\n\tNVIDIA Corporation from 2023-03-01\n"))
        out = aggregate.aggregate(ROOT / "tests" / "fixtures" / "raw", self.cfg)
        nv = next(c for c in out["contributors"] if c["login"] == "nvdev")
        self.assertEqual(nv["source"], "dated")
        self.assertEqual([h["company"] for h in nv["history"]], ["Intel", "NVIDIA"])
        self.assertNotIn("history", next(c for c in out["contributors"] if c["login"] == "suse-dev"))


if __name__ == "__main__":
    unittest.main()
