# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Every source file starts with the SPDX license header (see CONTRIBUTING.md, "License headers")."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Extensions that need the header, with their comment prefix. Add ".html" or ".yml" here if OSRB says those need it too.
COMMENT = {".py": "#", ".js": "//"}
COPYRIGHT = r"SPDX-FileCopyrightText: Copyright \(c\) \d{4} NVIDIA CORPORATION & AFFILIATES\. All rights reserved\."
LICENSE = "SPDX-License-Identifier: Apache-2.0"


def sources():
    """Tracked files plus new ones not yet staged (but not ignored), so a brand-new file is checked before `git add`."""
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return sorted({p for p in out.split("\0") if Path(p).suffix in COMMENT and (ROOT / p).is_file()})


def has_header(path):
    """The two header lines, exactly, as the first lines of the file (after a shebang if there is one)."""
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    if lines and lines[0].startswith("#!"):
        lines = lines[1:]
    prefix = COMMENT[Path(path).suffix]
    return (len(lines) >= 2
            and re.fullmatch(re.escape(prefix) + " " + COPYRIGHT, lines[0]) is not None
            and lines[1] == prefix + " " + LICENSE)


class LicenseHeaderTest(unittest.TestCase):
    def test_every_source_file_has_the_header(self):
        missing = [p for p in sources() if not has_header(p)]
        self.assertEqual(missing, [], "put the two SPDX lines first (see CONTRIBUTING.md, License headers) in: " + ", ".join(missing))


if __name__ == "__main__":
    unittest.main()
