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


def run(*added):
    text = new_text(*added)
    n = len(BASE.splitlines())
    return ca.problems(text, BASE, set(range(n + 1, n + 1 + len(added))))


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

    def test_the_companys_own_pr_does_not_set_the_spelling(self):
        # two new lines spelling one new company two ways: neither is "already spelled" in the base config
        self.assertEqual(run("a: Newco Inc.  # A", "b: Newco  # B"), [])


if __name__ == "__main__":
    unittest.main()
