# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Every source file starts with the SPDX license header (see CONTRIBUTING.md, "License headers")."""
import re
import shlex
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Extensions that need the header, with their comment prefix. Add ".html" or ".yml" here if OSRB says those need it too.
# A file with another (or no) extension that starts with a shebang is a script and needs it too, with "#".
COMMENT = {".py": "#", ".js": "//", ".sh": "#"}
COPYRIGHT = r"SPDX-FileCopyrightText: Copyright \(c\) \d{4} NVIDIA CORPORATION & AFFILIATES\. All rights reserved\."
LICENSE = "SPDX-License-Identifier: Apache-2.0"


def interpreter(shebang):
    """The command a shebang line runs: `#!/usr/bin/env -S node --x` and `#!/usr/bin/node` both give "node"."""
    text = shebang[2:].decode("utf-8", "replace")
    try:
        words = shlex.split(text)  # drops the quotes in `env -S "node"`
    except ValueError:  # an unbalanced quote: fall back to plain words
        words = text.split()
    if words and Path(words[0]).name == "env":
        rest, skip = words[1:], False
        words = []
        for w in rest:  # env's options, some with an operand of their own (-u NAME), and NAME=value settings come before the command
            if skip: skip = False
            elif w in ("-u", "-C", "-P", "--unset", "--chdir", "--split-string-path"): skip = True
            elif not w.startswith("-") and "=" not in w:
                words = rest[rest.index(w):]
                break
    return Path(words[0]).name if words else ""


def comment_prefix(path, root=ROOT):
    """The comment syntax of a file that needs the header, or None for a file that does not."""
    prefix = COMMENT.get(Path(path).suffix)
    if prefix:
        return prefix
    try:
        with (root / path).open("rb") as f:
            first = f.readline(200)
    except OSError:
        return None
    if not first.startswith(b"#!"):
        return None
    # A script with no known extension, such as .githooks/commit-msg. Node reads "//" comments, so its header uses those.
    return "//" if interpreter(first) in ("node", "nodejs") else "#"


def sources():
    """Tracked files plus new ones not yet staged (but not ignored), so a brand-new file is checked before `git add`."""
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return sorted({p for p in out.split("\0") if p and (ROOT / p).is_file() and comment_prefix(p)})


def has_header(path, root=ROOT):
    """The two header lines, exactly, as the first lines of the file (after a shebang if there is one)."""
    lines = (root / path).read_text(encoding="utf-8", errors="replace").splitlines()  # only the first lines matter, so a stray byte later must not crash
    if lines and lines[0].startswith("#!"):
        lines = lines[1:]
    prefix = comment_prefix(path, root)
    return (len(lines) >= 2
            and re.fullmatch(re.escape(prefix) + " " + COPYRIGHT, lines[0]) is not None
            and lines[1] == prefix + " " + LICENSE)


class LicenseHeaderTest(unittest.TestCase):
    def test_every_source_file_has_the_header(self):
        missing = [p for p in sources() if not has_header(p)]
        self.assertEqual(missing, [], "put the two SPDX lines first (see CONTRIBUTING.md, License headers) in: " + ", ".join(missing))


class ScriptHeaderTest(unittest.TestCase):
    """Scripts without a .py or .js extension are held to the same rule."""
    HEADER = "# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.\n# SPDX-License-Identifier: Apache-2.0\n"

    def _root(self, files):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        for name, text in files.items():
            (root / name).write_text(text)
        return root

    def test_a_script_with_a_shebang_and_no_extension_needs_the_header(self):
        root = self._root({"hook": "#!/bin/sh\n" + self.HEADER + "echo hi\n", "bare": "#!/bin/sh\necho hi\n"})
        self.assertEqual(comment_prefix("hook", root), "#")
        self.assertTrue(has_header("hook", root))       # the header after the shebang
        self.assertFalse(has_header("bare", root))      # a script with none

    def test_a_node_script_with_no_extension_uses_slash_comments(self):
        header = self.HEADER.replace("# ", "// ")
        root = self._root({"cli": "#!/usr/bin/env node\n" + header + "run()\n", "bad": "#!/usr/bin/env node\n" + self.HEADER + "run()\n"})
        self.assertEqual(comment_prefix("cli", root), "//")
        self.assertTrue(has_header("cli", root))
        self.assertFalse(has_header("bad", root))       # "#" lines are not JavaScript comments

    def test_the_interpreter_is_the_command_not_a_directory_name(self):
        root = self._root({"py": "#!/opt/node/bin/python3\n" + self.HEADER, "n1": "#!/usr/bin/node\n", "n2": "#!/usr/bin/env -S node --x\n", "n3": "#!/usr/bin/env -S -u NODE_OPTIONS node\n", "n4": "#!/usr/bin/env -S \"node\" --x\n"})
        self.assertEqual([comment_prefix(n, root) for n in ("py", "n1", "n2", "n3", "n4")], ["#", "//", "//", "//", "//"])

    def test_a_stray_non_utf8_byte_in_the_body_does_not_crash(self):
        root = self._root({})
        (root / "tool").write_bytes(b"#!/bin/sh\n" + self.HEADER.encode() + b"# caf\xe9\n")
        self.assertTrue(has_header("tool", root))

    def test_a_dot_sh_file_needs_the_header_even_without_a_shebang(self):
        root = self._root({"a.sh": "echo hi\n", "b.sh": self.HEADER + "echo hi\n"})
        self.assertFalse(has_header("a.sh", root))
        self.assertTrue(has_header("b.sh", root))

    def test_other_files_are_not_asked_for_a_header(self):
        root = self._root({"LICENSE": "text\n", "notes.md": "# a heading\n", "data.yml": "a: 1\n"})
        self.assertTrue(all(comment_prefix(n, root) is None for n in ("LICENSE", "notes.md", "data.yml")))  # "# a heading" is not a shebang

    def test_the_repository_scripts_are_covered(self):
        self.assertIn(".githooks/commit-msg", sources())


if __name__ == "__main__":
    unittest.main()
