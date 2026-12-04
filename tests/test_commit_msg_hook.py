# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""The commit-msg hook in .githooks rejects a commit with no DCO sign-off (see CONTRIBUTING.md)."""
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / ".githooks" / "commit-msg"
SHA = "a" * 40


def run(message):
    with tempfile.NamedTemporaryFile("w", suffix=".txt") as f:
        f.write(message)
        f.flush()
        return subprocess.run(["sh", str(HOOK), f.name], capture_output=True, text=True)


class CommitMsgHookTest(unittest.TestCase):
    def test_rejects_a_message_without_a_sign_off(self):
        r = run("fix: something\n\nbody\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("git commit -s", r.stderr)

    def test_accepts_a_signed_off_message(self):
        self.assertEqual(run("fix: something\n\nSigned-off-by: Ada Lovelace <ada@example.com>\n").returncode, 0)

    def test_a_sign_off_in_a_comment_line_does_not_count(self):
        self.assertEqual(run("fix: something\n\n# Signed-off-by: Ada Lovelace <ada@example.com>\n").returncode, 1)

    def test_a_sign_off_with_no_email_does_not_count(self):
        self.assertEqual(run("fix: something\n\nSigned-off-by: Ada Lovelace\n").returncode, 1)

    def test_allows_merge_commits(self):
        self.assertEqual(run("Merge branch 'main' into feature\n").returncode, 0)

    def test_allows_the_dco_remediation_commit(self):
        self.assertEqual(run(f"DCO Remediation Commit for Ada <ada@example.com>\n\nI, Ada <ada@example.com>, hereby add my Signed-off-by to this commit: {SHA}\n").returncode, 0)


if __name__ == "__main__":
    unittest.main()
