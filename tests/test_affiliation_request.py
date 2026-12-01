# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "collector"))
sys.path.insert(0, str(ROOT / "tools"))
import aggregate  # noqa: E402
import affiliation_request as ar  # noqa: E402

CONFIG = """internal_companies:
- NVIDIA
email_domains:
  nvidia.com: NVIDIA
  fireworks.ai: Fireworks AI
company_aliases: {}
login_overrides:
  Existing: NVIDIA  # Someone
  taken: Fireworks AI  # Someone else

# a comment about the next block
bots:
- dependabot
free_email_domains:
- gmail.com
"""

ISSUE = """### Company

Fireworks AI Inc.

### GitHub logins

alice
@Bob, https://github.com/carol
existing, taken, ghost

### Email domains

fireworks.ai, new.example.com, GMAIL.com, nvidia.com

### Consent

- [x] I am one of these people
"""

PEOPLE = {"alice": ("alice", "Alice A"), "bob": ("Bob", None), "carol": ("carol", "Carol C # x"),
          "existing": ("Existing", "Someone"), "taken": ("taken", "Someone else")}


def lookup(login):
    return PEOPLE.get(login.lower())


def cfg_of(text, tmp):
    path = Path(tmp) / "config" / "affiliations.yml"
    path.parent.mkdir(exist_ok=True)
    path.write_text(text)
    (Path(tmp) / "data").mkdir(exist_ok=True)
    return aggregate.load_cfg(path)


class AffiliationRequestTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cfg = cfg_of(CONFIG, self.tmp.name)

    def plan(self, text=ISSUE):
        return ar.plan(ar.parse_issue(text), self.cfg, 7, lookup)

    def test_parse_issue_form(self):
        f = ar.parse_issue(ISSUE.replace("fireworks.ai, new.example.com, GMAIL.com, nvidia.com", "_No response_"))
        self.assertEqual(f["Company"], "Fireworks AI Inc.")
        self.assertEqual(f["Email domains"], "")
        self.assertIn("carol", f["GitHub logins"])

    def test_logins_are_cleaned(self):
        logins, rejected = ar.split_logins("alice\n@Bob, https://github.com/carol/ ALICE  bad_login!")
        self.assertEqual(logins, ["alice", "Bob", "carol"])  # the @ and the URL are dropped, the repeat (any case) is dropped
        self.assertEqual(rejected, ["bad_login!"])

    def test_company_uses_the_configured_spelling(self):
        r = self.plan()
        self.assertEqual(r["company"], "Fireworks AI")  # "Fireworks AI Inc." has the same key as the config's name

    def test_what_is_added_skipped_and_why(self):
        r = self.plan()
        self.assertEqual([l for l, _ in r["added"]], ["alice", "Bob", "carol"])  # the login as GitHub spells it
        self.assertEqual(r["conflicts"], [("Existing", "NVIDIA")])               # another company: left for a maintainer
        self.assertEqual(r["already"], [("taken", "Fireworks AI")])              # the same company: nothing to do
        self.assertEqual(r["not_found"], ["ghost"])
        self.assertEqual(r["domains_added"], ["new.example.com"])
        self.assertEqual(r["domains_already"], [("fireworks.ai", "Fireworks AI")])
        self.assertEqual(r["domains_conflicts"], [("nvidia.com", "NVIDIA")])
        self.assertEqual(r["domains_rejected"], ["gmail.com (personal mail)"])

    def test_edit_keeps_the_file_and_adds_named_lines(self):
        r = self.plan()
        new = ar.apply(CONFIG, r)
        self.assertEqual(yaml.safe_load(new)["login_overrides"]["alice"], "Fireworks AI")
        self.assertEqual(yaml.safe_load(new)["email_domains"]["new.example.com"], "Fireworks AI")
        self.assertIn("  alice: Fireworks AI  # Alice A, self-declared in #7\n", new)
        self.assertIn("  Bob: Fireworks AI  # Bob (no public name on GitHub), self-declared in #7\n", new)
        self.assertIn("  carol: Fireworks AI  # Carol C x, self-declared in #7\n", new)  # a # in a name would end the comment early
        self.assertIn("\n\n# a comment about the next block\nbots:", new)               # the rest of the file is untouched
        removed = [l for l in CONFIG.split("\n") if l not in new.split("\n")]
        self.assertEqual(removed, [])

    def test_unusual_values_are_quoted(self):
        self.assertEqual(ar.scalar("true", key=True), '"true"')
        self.assertEqual(ar.scalar("Acme: Inc"), '"Acme: Inc"')
        self.assertEqual(ar.scalar("Tom & Jerry"), "Tom & Jerry")  # an & inside is fine, at the start it is an anchor
        self.assertEqual(ar.scalar("&Co"), '"&Co"')
        self.assertEqual(ar.scalar("Red Hat"), "Red Hat")
        self.assertEqual(ar.scalar("Company #1"), '"Company #1"')

    def test_company_written_by_a_hostile_issue_stays_one_value(self):
        text = ISSUE.replace("Fireworks AI Inc.", "X\n  evil: NVIDIA")
        r = self.plan(text)
        self.assertEqual(yaml.safe_load(ar.apply(CONFIG, r))["login_overrides"].get("evil"), None)

    def test_refusals(self):
        self.assertIn("consent", self.plan(ISSUE.replace("[x]", "[ ]"))["error"])
        self.assertIn("company", self.plan(ISSUE.replace("Fireworks AI Inc.", "_No response_"))["error"].lower())
        self.assertIn("login or email domain", self.plan("### Company\n\nAcme\n\n### Consent\n\n- [x] ok")["error"])
        many = "\n".join(f"user{i}" for i in range(ar.MAX_LOGINS + 1))
        self.assertIn("At most", self.plan(f"### Company\n\nAcme\n\n### GitHub logins\n\n{many}\n\n### Consent\n\n- [x] ok")["error"])

    def test_report_is_safe_and_says_what_happens(self):
        text = ar.report(self.plan(), 7)
        self.assertIn("**3 to add**", text)
        self.assertIn("Existing is NVIDIA", text)
        self.assertNotIn("@Bob", ar.report(self.plan(ISSUE.replace("alice", "@everyone")), 7).replace("@​", ""))
        self.assertIn("Nothing to change", ar.report(self.plan("### Company\n\nNVIDIA\n\n### GitHub logins\n\nexisting\n\n### Consent\n\n- [x] ok"), 7))


if __name__ == "__main__":
    unittest.main()
