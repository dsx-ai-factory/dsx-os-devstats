# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import why  # noqa: E402

DATA = {"contributors": [
    {"login": "Placed", "company": "Red Hat", "source": "signoff"},
    {"login": "typed", "company": "Acme", "source": "profile"},
    {"login": "runai", "company": "Run:ai", "source": "profile"},
    {"login": "declared", "company": "Run:ai", "source": "manual"},
    {"login": "indie", "company": "Unaffiliated / Unknown", "source": "dated"},
    {"login": "moved", "company": "Intel", "source": "dated"},
    {"login": "nobody", "company": "Unaffiliated / Unknown", "source": "unknown"},
    {"login": None, "company": "Unaffiliated / Unknown", "source": "unknown"},
], "excluded": [{"login": "some[bot]", "kind": "bot", "is_login": True}, {"login": "alice", "kind": "unlinked", "is_login": False}]}


class ExplainTest(unittest.TestCase):
    def text(self, login):
        return "\n".join(why.explain(login, DATA))

    def test_placed_person_names_the_signal(self):
        t = self.text("placed")  # the login is matched without regard to case
        self.assertIn("Red Hat", t)
        self.assertIn("Signed-off-by", t)

    def test_profile_text_is_called_the_weakest_signal(self):
        self.assertIn("weakest", self.text("typed"))

    def test_run_ai_points_to_public_org_membership(self):
        self.assertIn("nvidia or dsx-ai-factory", self.text("runai"))

    def test_a_declared_run_ai_is_not_promised_a_change(self):
        self.assertNotIn("nvidia or dsx-ai-factory", self.text("declared"))

    def test_independent_declaration_gets_its_own_guidance(self):
        t = self.text("indie")
        self.assertIn("dated_affiliations", t)
        self.assertNotIn("public email", t)  # the weaker signals cannot change it

    def test_a_dated_employer_is_not_called_independent(self):
        t = self.text("moved")
        self.assertIn("Intel", t)
        self.assertNotIn("no employer", t)  # it names an employer, so it must not say there is none
        self.assertIn("overrides every email and org signal", t)

    def test_the_options_say_what_must_be_mapped(self):
        t = self.text("nobody")
        self.assertIn("email_domains", t)
        self.assertIn("org_companies", t)

    def test_no_signal_lists_the_ways_to_fix_it(self):
        t = self.text("nobody")
        self.assertIn("No signal", t)
        for part in ("company email", "public email", "membership", "pull request"):
            self.assertIn(part, t)

    def test_excluded_and_missing_logins(self):
        self.assertIn("excluded", self.text("some[bot]"))
        self.assertIn("not in the data", self.text("never-seen"))
        self.assertIn("not in the data", self.text("alice"))  # an unlinked author name is not a login

    def test_every_signal_the_collector_can_name_has_a_sentence(self):
        for source in ("manual", "dated", "email", "signoff", "profile_email", "org", "profile"):
            self.assertIn(source, why.SIGNALS)


if __name__ == "__main__":
    unittest.main()
