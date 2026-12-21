# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
import unittest
from pathlib import Path

PAGE = (Path(__file__).resolve().parents[1] / "site" / "index.html").read_text()


class SignalShownOnlyInTheLookupTest(unittest.TestCase):
    """The tables do not show how a person's company was decided; the "Check or fix your affiliation" box does. data.json keeps `source`."""

    def test_tables_carry_no_tooltip_or_hint_for_the_signal(self):
        for text in ("BASIS", "how it was determined", "title=\"${esc(SIGNALS"):
            self.assertNotIn(text, PAGE, f"the page still mentions the signal: {text}")
        self.assertEqual(PAGE.count("SIGNALS["), 1)  # read in one place only: the lookup

    def test_company_tag_and_affiliation_links_remain(self):
        self.assertIn('<span class="tag ${cls(c)}">${esc(label(c.company))}</span>', PAGE)  # contributor table company tag, no tooltip
        self.assertIn('affLink("add", { logins: c.login })', PAGE)                           # "add" next to an unaffiliated person
        self.assertIn("affLink(`Add people to ${esc(label(c.company))}`", PAGE)              # drilldown link of a company

    def test_lookup_is_the_last_card_and_names_every_signal(self):
        self.assertLess(PAGE.index('id="pcard"'), PAGE.index('id="lookup"'))              # below the Contributions card, after the dates and filters
        self.assertLess(PAGE.index('id="lookup"'), PAGE.index('id="definition"'))         # and still inside the page's cards
        self.assertIn('<a href="#lookup">Check or fix your affiliation</a>', PAGE)                         # reachable from the section links at the top
        for source in ("manual", "dated", "email", "signoff", "profile_email", "org", "profile"):
            self.assertIn(f"{source}:", PAGE[PAGE.index("const SIGNALS"):PAGE.index("const lookupIn")])

    def test_lookup_edge_cases(self):
        start = PAGE.index("const lookupIn")
        lookup = PAGE[start:PAGE.index("if (lk.value.trim()) syncLookup();", start) + 40]
        self.assertIn("e.is_login !== false", lookup)                   # an unlinked commit author's name is not a login
        self.assertIn('p.source === "dated"', lookup)                   # an Independent declaration gets its own guidance
        self.assertIn("if (!lk.value && qs.get(\"login\"))", lookup)  # input typed while data.json loads is kept
        self.assertIn("if (lk.value.trim()) syncLookup();", lookup)

    def test_unaffiliated_person_gets_the_line_builder(self):
        start = PAGE.index("const lookupIn")
        lookup = PAGE[start:PAGE.index("if (lk.value.trim()) syncLookup();", start)]
        self.assertIn('id="lkdecl"', lookup)
        self.assertIn("DevStats.affiliationLine(p.login, co.value, nm.value)", lookup)  # the line comes from the tested helper
        self.assertIn("navigator.clipboard", lookup)
        self.assertLess(lookup.index('p.source === "dated"'), lookup.index('id="lkdecl"'))  # not offered to a dated declaration


if __name__ == "__main__":
    unittest.main()
