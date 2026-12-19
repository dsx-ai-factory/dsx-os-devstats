# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
import unittest
from pathlib import Path

PAGE = (Path(__file__).resolve().parents[1] / "site" / "index.html").read_text()


class SignalNotShownTest(unittest.TestCase):
    """The dashboard does not show how a person's company was decided; data.json keeps `source` for agents."""

    def test_no_label_tooltip_or_hint_for_the_signal(self):
        for text in ("BASIS", "how it was determined", ".source"):
            self.assertNotIn(text, PAGE, f"the page still mentions the signal: {text}")

    def test_company_tag_and_affiliation_links_remain(self):
        self.assertIn('<span class="tag ${cls(c)}">${esc(label(c.company))}</span>', PAGE)  # contributor table company tag
        self.assertIn('affLink("add", { logins: c.login })', PAGE)                           # "add" next to an unaffiliated person
        self.assertIn("affLink(`Add people to ${esc(label(c.company))}`", PAGE)              # drilldown link of a company


if __name__ == "__main__":
    unittest.main()
