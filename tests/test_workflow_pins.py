# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Every third-party action in a workflow is pinned to a full commit SHA, not a tag that could be moved."""
import re
import unittest
from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")


def uses_in(text):
    """Every `uses:` value in a workflow: on a job (a reusable workflow) or on a step. Local `./` references are not third-party."""
    jobs = (yaml.safe_load(text) or {}).get("jobs") or {}
    found = []
    for job in jobs.values():
        found.append(job.get("uses"))
        found += [step.get("uses") for step in job.get("steps") or []]
    return [str(u) for u in found if u and not str(u).startswith("./")]


def references():
    return [(f.name, ref) for f in sorted(WORKFLOWS.glob("*.y*ml")) for ref in uses_in(f.read_text(encoding="utf-8"))]


class WorkflowPinTest(unittest.TestCase):
    def test_actions_are_pinned_to_a_commit(self):
        loose = [f"{name}: {ref}" for name, ref in references() if not PINNED.match(ref)]
        self.assertEqual(loose, [], "pin each action to a full commit SHA, with the version in a trailing comment (Dependabot keeps them current): " + ", ".join(loose))

    def test_the_check_sees_the_workflows(self):
        self.assertGreaterEqual(len(references()), 9)

    def test_a_flow_style_step_and_a_reusable_workflow_are_read(self):
        text = "jobs:\n  a:\n    steps:\n      - { uses: actions/checkout@v4 }\n  b:\n    uses: org/repo/.github/workflows/x.yml@main\n"
        self.assertEqual(uses_in(text), ["actions/checkout@v4", "org/repo/.github/workflows/x.yml@main"])

    def test_a_quoted_sha_is_accepted_and_local_actions_are_skipped(self):
        sha = "0057852bfaa89a56745cba8c7296529d2fc39830"
        text = f"jobs:\n  a:\n    steps:\n      - uses: 'actions/cache@{sha}'\n      - uses: ./local\n"
        self.assertEqual(uses_in(text), [f"actions/cache@{sha}"])
        self.assertTrue(all(PINNED.match(r) for r in uses_in(text)))

    def test_a_tag_is_not_a_pin(self):
        self.assertIsNone(PINNED.match("actions/checkout@v4"))
        self.assertIsNotNone(PINNED.match("actions/cache/restore@0057852bfaa89a56745cba8c7296529d2fc39830"))


if __name__ == "__main__":
    unittest.main()
