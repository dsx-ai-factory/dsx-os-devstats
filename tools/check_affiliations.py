#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Check the lines a pull request adds to config/affiliations.yml.

    python3 tools/check_affiliations.py --base origin/main

Only added lines are checked, so entries that are already there are left alone:
  - a new `login_overrides` line ends with a comment saying who the person is (every manual affiliation has one);
  - the company of a new `login_overrides` or `email_domains` line is spelled the way the config already spells it
    (`Fireworks AI`, not `Fireworks AI Inc.`).
The existing spellings are read from the base branch, so a PR cannot make its own spelling the right one. Run by the `test`
workflow on pull requests.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "collector"))
import aggregate  # noqa: E402

CONFIG = "config/affiliations.yml"
NEEDS_COMMENT = {"login_overrides"}
COMPANY_SECTIONS = {"login_overrides", "email_domains"}
ENTRY = re.compile(r"""^\s+(?P<key>[^\s#:][^:]*?):\s+(?P<value>"[^"]*"|'[^']*'|[^#]*?)\s*(?:#\s*(?P<comment>.*?))?\s*$""")


def added_line_numbers(diff):
    """Line numbers, in the new file, of the lines a `git diff -U0` adds."""
    out = set()
    for m in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", diff, re.M):
        start, count = int(m[1]), int(m[2]) if m[2] is not None else 1
        out.update(range(start, start + count))
    return out


def configured_names(base_text):
    """{company key: the spelling the base config uses}."""
    base = yaml.safe_load(base_text) or {}
    names = [*(base.get("internal_companies") or []), *(base.get("email_domains") or {}).values(),
             *(base.get("org_companies") or {}).values(), *(base.get("company_aliases") or {}).values()]
    return aggregate.configured_names({"internal_companies": base.get("internal_companies") or [], "canonical": {n.lower(): n for n in names}})


def problems(new_text, base_text, added):
    """[(line number, message)] for the added lines of the new text."""
    known, section, out = configured_names(base_text), None, []
    for number, line in enumerate(new_text.splitlines(), 1):
        top = re.match(r"^([A-Za-z_]+):", line)
        if top:
            section = top[1]
        if number not in added or section not in COMPANY_SECTIONS:
            continue
        m = ENTRY.match(line)
        if not m or line.lstrip().startswith("-"):
            continue
        company = m["value"].strip().strip("\"'")
        if section in NEEDS_COMMENT and not (m["comment"] or "").strip():
            out.append((number, f"`{m['key']}` needs a comment after the company saying who the person is, e.g. `# Mona Lisa Octocat`"))
        spelled = known.get(aggregate.company_key(company)) if company else None
        if spelled and spelled != company:
            out.append((number, f"`{company}` is already spelled `{spelled}` in the config; use that spelling"))
    return out


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True, help="the branch the pull request goes into, e.g. origin/main")
    a = ap.parse_args()
    fork = git("merge-base", a.base, "HEAD").strip()
    base_text = git("show", f"{fork}:{CONFIG}")
    diff = git("diff", "-U0", fork, "--", CONFIG)
    found = problems((ROOT / CONFIG).read_text(encoding="utf-8"), base_text, added_line_numbers(diff))
    for number, message in found:
        print(f"::error file={CONFIG},line={number}::{message}")
    print(f"{len(found)} problem(s) in the lines added to {CONFIG}" if found else f"the lines added to {CONFIG} are fine")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
