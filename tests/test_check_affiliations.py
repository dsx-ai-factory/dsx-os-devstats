# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_affiliations as ca  # noqa: E402

BASE = """internal_companies:
- NVIDIA
email_domains:
  fireworks.ai: Fireworks AI
company_aliases: {}
login_overrides:
  old: NVIDIA
"""


def new_text(*added):
    return BASE + "".join(f"  {x}\n" for x in added)


def run(*added, author=None):
    text = new_text(*added)
    n = len(BASE.splitlines())
    return ca.problems(text, BASE, set(range(n + 1, n + 1 + len(added))), author)


class AddedLinesTest(unittest.TestCase):
    def test_reads_the_new_side_of_each_hunk(self):
        diff = "@@ -10,0 +11,2 @@ x\n+a\n+b\n@@ -20 +22 @@\n-c\n+d\n@@ -30,2 +31,0 @@\n-e\n-f\n"
        self.assertEqual(ca.added_line_numbers(diff), {11, 12, 22})


class ProblemsTest(unittest.TestCase):
    def test_a_commented_line_with_a_known_company_is_fine(self):
        self.assertEqual(run("alice: Fireworks AI  # Alice Smith"), [])

    def test_a_new_login_without_a_comment_is_reported(self):
        out = run("alice: NVIDIA")
        self.assertEqual(len(out), 1)
        self.assertIn("comment", out[0][1])

    def test_an_empty_comment_is_reported(self):
        self.assertEqual(len(run("alice: NVIDIA  #")), 1)

    def test_another_spelling_of_a_known_company_is_reported(self):
        out = run("alice: Fireworks AI Inc.  # Alice Smith")
        self.assertEqual(len(out), 1)
        self.assertIn("Fireworks AI", out[0][1])

    def test_quoted_companies_are_read(self):
        self.assertEqual(run('alice: "Fireworks AI"  # Alice Smith'), [])
        self.assertEqual(len(run('alice: "fireworks ai"  # Alice Smith')), 1)

    def test_escaped_quotes_and_quoted_logins_are_read(self):
        # what site/stats.js affiliationLine writes for a company with quotes, and for a login YAML would read as a number
        self.assertEqual(ca.parse_entry('  alice: "Foo: \\"Bar\\""  # Alice Smith'), ("alice", 'Foo: "Bar"', "Alice Smith"))
        self.assertEqual(ca.parse_entry("  alice: 'It''s Co'  # Alice Smith"), ("alice", "It's Co", "Alice Smith"))
        self.assertEqual(ca.parse_entry('  "0123": Acme  # Alice Smith'), ("0123", "Acme", "Alice Smith"))
        self.assertIsNone(ca.parse_entry('  alice: "never closed  # Alice Smith'))
        self.assertEqual(ca.parse_entry('  alice: "fireworks\\u0020ai\\""  # Alice Smith'), ("alice", 'fireworks ai"', "Alice Smith"))  # YAML escapes are decoded
        self.assertEqual(len(run('alice: "fireworks\\u0020ai"  # Alice Smith')), 1)  # so a wrong spelling is still caught
        self.assertEqual(run('alice: "Fireworks\\u0020AI"  # Alice Smith'), [])
        self.assertIsNone(ca.parse_entry('  alice: "bad \\q escape"  # Alice Smith'))  # not valid YAML
        self.assertEqual(run('"0123": Brand New Co  # Alice Smith'), [])
        self.assertEqual(run('alice: "Foo: \\"Bar\\""  # Alice Smith'), [])

    def test_a_new_company_is_accepted_as_typed(self):
        self.assertEqual(run("alice: Brand New Co  # Alice Smith"), [])

    def test_lines_that_were_already_there_are_not_checked(self):
        text = BASE.replace("old: NVIDIA", "old: Nvidia")  # no comment, odd spelling, but not added
        self.assertEqual(ca.problems(text, BASE, set()), [])

    def test_a_new_email_domain_needs_no_comment_but_a_known_spelling(self):
        text = BASE.replace("email_domains:\n", "email_domains:\n  new.example: Fireworks AI Inc.\n")
        out = ca.problems(text, BASE, {4})
        self.assertEqual(len(out), 1)
        self.assertIn("Fireworks AI", out[0][1])
        self.assertEqual(ca.problems(BASE.replace("email_domains:\n", "email_domains:\n  ok.example: Fireworks AI\n"), BASE, {4}), [])

    def test_a_company_that_only_appears_in_overrides_sets_the_spelling(self):
        base = BASE + "  bob: Walmart  # Bob\n"
        text = base + "  alice: Walmart Inc.  # Alice Smith\n"
        n = len(base.splitlines())
        out = ca.problems(text, base, {n + 1})
        self.assertEqual(len(out), 1)
        self.assertIn("Walmart", out[0][1])

    def test_a_company_that_only_appears_in_dated_entries_sets_the_spelling(self):
        base = BASE.replace("company_aliases: {}", "dated_affiliations:\n  carol:\n    employers:\n      - {company: Amphenol Communications Solutions}\ncompany_aliases: {}")
        text = base + "  alice: Amphenol Communications Solutions Inc.  # Alice\n"
        self.assertEqual(len(ca.problems(text, base, {len(base.splitlines()) + 1})), 1)

    def test_a_hash_without_a_space_before_it_is_not_a_comment(self):
        self.assertEqual(len(run("alice: NVIDIA# Alice Smith")), 1)
        self.assertEqual(run("alice: NVIDIA  # Alice Smith"), [])

    def test_an_inline_section_is_rejected(self):
        text = BASE.replace("login_overrides:\n  old: NVIDIA\n", "login_overrides: {old: NVIDIA, alice: Nvidia}\n")
        out = ca.problems(text, BASE, {len(text.splitlines())})
        self.assertEqual(len(out), 1)
        self.assertIn("inline", out[0][1])

    def test_an_entry_split_over_two_lines_is_rejected(self):
        out = run("alice:", "  NVIDIA  # Alice Smith")
        self.assertEqual([m for _, m in out if "one-line" in m].__len__(), 2)

    def test_the_companys_own_pr_does_not_set_the_spelling(self):
        # two new lines spelling one new company two ways: neither is "already spelled" in the base config
        self.assertEqual(run("a: Newco Inc.  # A", "b: Newco  # B"), [])

    def test_a_person_can_only_declare_themselves(self):
        self.assertEqual(run("alice: NVIDIA  # Alice Smith", author="alice"), [])
        self.assertEqual(run("alice: NVIDIA  # Alice Smith", author="ALICE"), [])  # logins are not case sensitive
        out = run("alice: NVIDIA  # Alice Smith", author="bob")
        self.assertEqual(len(out), 1)
        self.assertIn("not the pull request author", out[0][1])

    def test_without_an_author_any_login_passes(self):
        self.assertEqual(run("alice: NVIDIA  # Alice Smith"), [])

    def test_lines_that_were_already_there_are_not_held_to_the_author(self):
        text = new_text("alice: NVIDIA  # Alice Smith")
        self.assertEqual(ca.problems(text, BASE, set(), "bob"), [])

    def test_a_dated_entry_is_also_the_authors_own(self):
        text = BASE + "dated_affiliations:\n  alice:\n    employers:\n      - {company: NVIDIA}\n"
        n = len(BASE.splitlines())
        added = set(range(n + 1, n + 5))
        self.assertEqual(ca.problems(text, BASE, added, "alice"), [])
        out = ca.problems(text, BASE, added, "bob")
        self.assertEqual(len(out), 1)
        self.assertIn("alice", out[0][1])

    def test_lines_added_under_someone_elses_dated_entry_are_flagged(self):
        base = BASE + "dated_affiliations:\n  bob:\n    emails: [bob@x.org]\n    employers:\n      - {company: Intel}\n"
        text = base.replace("emails: [bob@x.org]", "emails: [bob@x.org, mallory@x.org]")
        n = len(BASE.splitlines())
        out = ca.problems(text, base, {n + 3}, "alice")  # only the emails line changed; the `bob:` header was already there
        self.assertEqual(len(out), 1)
        self.assertIn("`bob`", out[0][1])
        self.assertEqual(ca.problems(text, base, {n + 3}, "bob"), [])  # bob editing his own entry is fine

    def test_a_flow_style_sibling_entry_is_checked_as_its_own_header(self):
        base = BASE + "dated_affiliations:\n  alice:\n    employers:\n      - {company: Intel}\n"
        text = base + "  bob: {employers: [{company: Intel}]}\n"
        n = len(BASE.splitlines())
        out = ca.problems(text, base, {n + 5}, "alice")  # the new `bob:` line, under alice's block
        self.assertEqual(len(out), 1)
        self.assertIn("`bob`", out[0][1])
        self.assertEqual(ca.problems(text, base, {n + 5}, "bob"), [])

    def test_a_quoted_or_spaced_section_header_does_not_hide_the_author_check(self):
        for header in ('"login_overrides":', "'login_overrides':", "login_overrides :"):
            text = BASE.replace("login_overrides:", header) + "  bob: NVIDIA  # Bob\n"
            n = len(BASE.splitlines())
            out = ca.problems(text, BASE, {n + 1}, "alice")
            self.assertEqual(len(out), 1, header)
            self.assertIn("not the pull request author", out[0][1])

    def test_an_inline_dated_affiliations_is_rejected_but_the_empty_form_is_not(self):
        n = len(BASE.splitlines())
        inline = BASE + "dated_affiliations: {bob: {employers: [{company: Intel}]}}\n"
        out = ca.problems(inline, BASE, {n + 1}, "alice")
        self.assertEqual(len(out), 1)
        self.assertIn("inline", out[0][1])
        self.assertEqual(ca.problems(BASE + "dated_affiliations: {}\n", BASE, {n + 1}, "alice"), [])


if __name__ == "__main__":
    unittest.main()


OPT_BASE = BASE + "opt_out:\n  - early\n"


def opt(*added, author=None, on_request=False):
    """The problems for logins added to opt_out: how the list is written (by line) and whose logins they are (parsed)."""
    text = OPT_BASE + "".join(f"  - {x}\n" for x in added)
    n = len(OPT_BASE.splitlines())
    found = ca.opt_out_problems(text, set(range(n + 1, n + 1 + len(added))), author, on_request)
    return found + ca.parsed_problems(text, OPT_BASE, author, on_request, found)


class OptOutLinesTest(unittest.TestCase):
    def test_a_person_adds_their_own_login(self):
        self.assertEqual(opt("Octocat", author="octocat"), [])               # capitalisation does not matter
        self.assertEqual(opt('"octocat"  # leaving', author="octocat"), [])

    def test_someone_elses_login_is_rejected(self):
        found = opt("someone", author="octocat")
        self.assertEqual(len(found), 1)
        self.assertIn("not the pull request author", found[0][1])

    def test_a_maintainer_can_add_a_login_on_request(self):
        self.assertEqual(opt("someone", author="maintainer", on_request=True), [])

    def test_only_added_logins_are_checked(self):
        self.assertEqual(ca.parsed_problems(OPT_BASE, OPT_BASE, "octocat"), [])    # `early` is already there

    def test_a_line_that_is_not_one_login_is_rejected(self):
        self.assertEqual(len(ca.opt_out_problems(OPT_BASE + "  - a b\n", {len(OPT_BASE.splitlines()) + 1}, "a")), 1)
        text = BASE + "opt_out: [octocat]\n"
        n = len(BASE.splitlines()) + 1
        self.assertEqual(len(ca.opt_out_problems(text, {n}, "octocat")), 1)     # inline: one login per line

    def test_other_sections_are_not_affected(self):
        self.assertEqual(ca.opt_out_problems(new_text("someone: NVIDIA  # x"), {len(BASE.splitlines()) + 1}, "octocat"), [])

    def test_a_key_that_yaml_spells_with_an_escape_is_still_checked(self):
        # `"opt\u005fout"` is `opt_out` to YAML, but no line pattern sees it as that section
        text = BASE + '"opt\\u005fout":\n  - victim\n'
        found = ca.parsed_problems(text, BASE, "octocat")
        self.assertEqual(len(found), 1)
        self.assertIn("`victim` is added to `opt_out`", found[0][1])
        self.assertEqual(ca.parsed_problems(text, BASE, "maintainer", on_request=True), [])   # the maintainer path still works
        sneaky = BASE.replace("login_overrides:\n  old: NVIDIA", 'login_overrides:\n  old: NVIDIA\n  "vic\\u0074im": NVIDIA  # x')   # a login with an escape
        self.assertEqual([m for _, m in ca.parsed_problems(sneaky, BASE, "octocat")][0][:8], "`victim`")

    def test_a_login_the_line_checks_already_flagged_is_not_reported_twice(self):
        found = [(1, "`someone` is not the pull request author")]
        text = OPT_BASE + "  - someone\n"
        self.assertEqual(ca.parsed_problems(text, OPT_BASE, "octocat", flagged=found), [])


class LeftoverEntriesTest(unittest.TestCase):
    def test_an_opted_out_login_with_an_override_is_reported_on_its_line(self):
        text = BASE + "opt_out:\n  - OLD\n"                       # `old: NVIDIA` is a login_overrides line in BASE; case does not matter
        found = ca.leftover_problems(text)
        self.assertEqual([n for n, _ in found], [BASE.splitlines().index("  old: NVIDIA") + 1])
        self.assertIn("remove its `login_overrides` entry", found[0][1])

    def test_a_dated_entry_is_reported_too(self):
        text = "dated_affiliations:\n  alice:\n    employers:\n      - {company: Intel}\nopt_out:\n  - alice\n"
        found = ca.leftover_problems(text)
        self.assertEqual([n for n, _ in found], [2])
        self.assertIn("dated_affiliations", found[0][1])

    def test_nothing_is_reported_when_the_opted_out_login_has_no_entry(self):
        self.assertEqual(ca.leftover_problems(BASE + "opt_out:\n  - someone\n"), [])
        self.assertEqual(ca.leftover_problems(BASE), [])           # no opt_out at all
        self.assertEqual(ca.leftover_problems(BASE + "opt_out: []\n"), [])
