# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Every tracked source file starts with the SPDX license header (see CONTRIBUTING.md, "License headers")."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Extensions that need the header. Add ".html" or ".yml" here if OSRB says those need it too.
EXTENSIONS = {".py", ".js"}
COPYRIGHT = re.compile(r"SPDX-FileCopyrightText: Copyright \(c\) 20\d\d NVIDIA CORPORATION & AFFILIATES\. All rights reserved\.")
LICENSE = "SPDX-License-Identifier: Apache-2.0"


def tracked_sources():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if Path(p).suffix in EXTENSIONS and (ROOT / p).is_file()]


class LicenseHeaderTest(unittest.TestCase):
    def test_every_source_file_has_the_header(self):
        missing = []
        for rel in tracked_sources():
            head = (ROOT / rel).read_text(encoding="utf-8").splitlines()[:5]  # a shebang may come first
            if not (any(COPYRIGHT.search(l) for l in head) and any(LICENSE in l for l in head)):
                missing.append(rel)
        self.assertEqual(missing, [], "add the two SPDX lines (see CONTRIBUTING.md, License headers) to: " + ", ".join(missing))


if __name__ == "__main__":
    unittest.main()
