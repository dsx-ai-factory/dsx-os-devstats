# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Every third-party action in a workflow is pinned to a full commit SHA, not a tag that could be moved."""
import re
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
USES = re.compile(r"^\s*-?\s*uses:\s*(\S+)", re.M)
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")


def references():
    return [(f.name, ref) for f in sorted(WORKFLOWS.glob("*.y*ml")) for ref in USES.findall(f.read_text(encoding="utf-8")) if not ref.startswith("./")]


class WorkflowPinTest(unittest.TestCase):
    def test_actions_are_pinned_to_a_commit(self):
        loose = [f"{name}: {ref}" for name, ref in references() if not PINNED.match(ref)]
        self.assertEqual(loose, [], "pin each action to a full commit SHA, with the version in a trailing comment (Dependabot keeps them current): " + ", ".join(loose))

    def test_the_check_sees_the_workflows(self):
        self.assertGreaterEqual(len(references()), 9)

    def test_a_tag_is_not_a_pin(self):
        self.assertIsNone(PINNED.match("actions/checkout@v4"))
        self.assertIsNotNone(PINNED.match("actions/cache/restore@0057852bfaa89a56745cba8c7296529d2fc39830"))


if __name__ == "__main__":
    unittest.main()
