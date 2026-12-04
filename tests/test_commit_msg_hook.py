# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""The commit-msg hook in .githooks rejects a commit with no DCO sign-off (see CONTRIBUTING.md)."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / ".githooks" / "commit-msg"
SHA = "a" * 40
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@example.com",
       "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@example.com"}


def run(message):
    """The hook on a message file, from an empty directory that is not a repository, so no merge is in progress."""
    with tempfile.TemporaryDirectory() as d, tempfile.NamedTemporaryFile("w", suffix=".txt", dir=d) as f:
        f.write(message)
        f.flush()
        return subprocess.run(["sh", str(HOOK), f.name], capture_output=True, text=True, cwd=d, env=ENV)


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

    def test_trailing_whitespace_after_the_sign_off_is_ignored(self):
        self.assertEqual(run("fix: something\n\nSigned-off-by: Ada Lovelace <ada@example.com>  \t\n").returncode, 0)  # git strips it later
        self.assertEqual(run("fix: something\n\nSigned-off-by: Ada Lovelace  \n").returncode, 1)  # still needs an email

    def test_the_recovery_command_works_in_a_linked_worktree(self):
        # `.git` is a file there, so the message path comes from git, not from a fixed `.git/COMMIT_EDITMSG`
        r = run("fix: something\n")
        self.assertIn("--git-path COMMIT_EDITMSG", r.stderr)
        self.assertNotIn(".git/COMMIT_EDITMSG", r.stderr)

    def test_a_title_starting_with_merge_is_not_enough(self):
        self.assertEqual(run("Merge duplicate configuration entries\n").returncode, 1)  # an ordinary commit, which still fails DCO

    def test_allows_the_dco_remediation_commit(self):
        self.assertEqual(run(f"DCO Remediation Commit for Ada <ada@example.com>\n\nI, Ada <ada@example.com>, hereby add my Signed-off-by to this commit: {SHA}\n").returncode, 0)


class RealRepositoryTest(unittest.TestCase):
    """Real commits in a throwaway repository with the hook installed, to see what Git itself says about a merge."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.git("init", "-q", "-b", "main")
        self.git("config", "core.hooksPath", str(HOOK.parent))

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, check=True):
        return subprocess.run(["git", *args], cwd=self.dir, capture_output=True, text=True, env=ENV, check=check)

    def write(self, name, text):
        (Path(self.dir) / name).write_text(text)
        self.git("add", name)

    def signed(self, message):
        return self.git("commit", "-q", "-s", "-m", message)

    def branches(self, conflict):
        self.write("a", "base\n")
        self.signed("base")
        self.git("checkout", "-q", "-b", "side")
        self.write("a" if conflict else "b", "side\n")
        self.signed("side")
        self.git("checkout", "-q", "main")
        self.write("a" if conflict else "c", "main\n")
        self.signed("main")

    def test_an_unsigned_commit_titled_merge_is_rejected(self):
        self.write("a", "x\n")
        r = self.git("commit", "-q", "-m", "Merge duplicate configuration entries", check=False)
        self.assertNotEqual(r.returncode, 0)

    def test_a_merge_with_any_title_needs_no_sign_off(self):
        self.branches(conflict=False)
        r = self.git("merge", "-q", "--no-ff", "-m", "Combine the work", "side", check=False)  # not signed, not titled "Merge"
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_merge_finished_by_hand_after_a_conflict_needs_no_sign_off(self):
        self.branches(conflict=True)
        self.git("merge", "-q", "side", check=False)  # stops on the conflict
        self.write("a", "resolved\n")
        r = self.git("commit", "-q", "-m", "Resolve things", check=False)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_sign_off_line_that_git_strips_as_a_comment_is_rejected(self):
        self.git("config", "core.commentChar", "S")  # a line starting with "S" is now a comment, and --cleanup=strip removes it
        self.write("a", "x\n")
        r = self.git("commit", "-q", "--cleanup=strip", "-m", "fix: something\n\nSigned-off-by: Ada Lovelace <ada@example.com>", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("git commit -s", r.stderr)


if __name__ == "__main__":
    unittest.main()
