#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Check the lines a pull request adds to config/affiliations.yml.

    python3 tools/check_affiliations.py --base origin/main --author octocat

Only added lines are checked, so entries that are already there are left alone:
  - a person can only declare themselves: a new `login_overrides` line (or `dated_affiliations` entry) names the login of the
    pull request's author (`--author`). The merged pull request is the person's consent and stays in git history;
  - the same for `opt_out`: a new list item is the pull request author's own login, unless a maintainer processes a request
    that the person made in an issue (`--on-request`, set by the label `opt-out-on-request`). This is checked on the parsed file
    for all three sections, so a key YAML spells differently (`"opt\\u005fout":`) is not a way around it;
  - a login under `opt_out` has no `login_overrides` or `dated_affiliations` entry anywhere in the file (checked on the whole file,
    so a later declaration for an opted-out login is rejected too);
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
KEY = re.compile(r"^\s+(?P<key>[^\s#:'\"][^:]*?|\"[^\"]*\"|'[^']*'):\s+(?P<rest>\S.*)$")
UNSUPPORTED = "write it as one `login: Company  # who they are` line (no `{...}` form, and the company on the same line as the key)"


def added_line_numbers(diff):
    """Line numbers, in the new file, of the lines a `git diff -U0` adds."""
    out = set()
    for m in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", diff, re.M):
        start, count = int(m[1]), int(m[2]) if m[2] is not None else 1
        out.update(range(start, start + count))
    return out


def _quoted(rest):
    """(value, text after the closing quote) of a YAML quoted scalar at the start of `rest`, or None when it never closes or is
    not valid YAML. The closing quote is found by hand (a backslash escapes the next character in a double-quoted value, a doubled
    quote stands for one in a single-quoted one) and the value is decoded by PyYAML, so every escape (`\\u0020`, `\\x41`, `\\"`) means what it means to the collector."""
    q, i = rest[0], 1
    while i < len(rest):
        c = rest[i]
        if q == '"' and c == "\\":
            i += 2
        elif c == q and q == "'" and rest[i + 1:i + 2] == "'":
            i += 2
        elif c == q:
            try:
                value = yaml.safe_load(rest[:i + 1])
            except yaml.YAMLError:
                return None
            return (value, rest[i + 1:]) if isinstance(value, str) else None
        else:
            i += 1
    return None


def parse_entry(line):
    """(key, company, comment) of a one-line `key: company  # comment` entry, or None for any other layout. A comment needs
    whitespace before the `#`, as in YAML; `NVIDIA# x` is a company, not a comment."""
    m = KEY.match(line)
    if not m:
        return None
    rest = m["rest"]
    if rest[0] in "\"'":
        quoted = _quoted(rest)
        if quoted is None:
            return None
        value, tail = quoted
        if tail.strip() and not re.match(r"^\s+#", tail):
            return None
        comment = tail.strip()[1:].strip() if tail.strip() else ""
    else:
        cut = re.search(r"\s#", rest)
        value, comment = (rest[:cut.start()], rest[cut.start():].strip()[1:].strip()) if cut else (rest, "")
        if value.startswith("#"):  # `alice:  # note`: the company is on another line
            return None
    return m["key"].strip("\"'"), value.strip(), comment


def configured_names(base_text):
    """{company key: the spelling the base config uses}, from every place the config names a company."""
    base = yaml.safe_load(base_text) or {}
    dated = [x.get("company") for v in (base.get("dated_affiliations") or {}).values() for x in (v or {}).get("employers") or []]
    names = [*(base.get("internal_companies") or []), *(base.get("email_domains") or {}).values(),
             *(base.get("org_companies") or {}).values(), *(base.get("company_aliases") or {}).values(),
             *(base.get("login_overrides") or {}).values(), *dated]
    names = [str(n) for n in names if n]
    return aggregate.configured_names({"internal_companies": base.get("internal_companies") or [], "canonical": {n.lower(): n for n in names}})


DATED_KEY = re.compile(r"^  (?P<key>[^\s#:'\"][^:]*?|\"[^\"]*\"|'[^']*'):(?:\s.*)?$")  # an entry header, also when a flow value follows the colon


def problems(new_text, base_text, added, author=None):
    """[(line number, message)] for the added lines of the new text. With `author`, an added login must be the author's own."""
    known, section, dated_key, flagged, out = configured_names(base_text), None, None, set(), []
    for number, line in enumerate(new_text.splitlines(), 1):
        top = re.match(r"^[\"']?([A-Za-z_]+)[\"']?\s*:(.*)$", line)  # YAML also allows a quoted key and a space before the colon
        if top:
            section, dated_key = top[1], None
            rest = top[2].strip()
            inline = bool(rest) and not rest.startswith("#")
            if number in added and section in COMPANY_SECTIONS and inline:
                out.append((number, f"`{section}` is written inline; {UNSUPPORTED}"))
            if author and number in added and section == "dated_affiliations" and inline and rest != "{}":
                out.append((number, "`dated_affiliations` is written inline, so its logins cannot be checked; write one entry per person on its own lines"))
            continue
        if section == "dated_affiliations" and (m := DATED_KEY.match(line)):
            dated_key = m["key"].strip("\"'")
        if author and number in added and section == "dated_affiliations" and line.strip() and not line.lstrip().startswith("#"):
            # every added line of a dated entry, not only its header, must belong to the author: its emails also attach login-less commits
            if (dated_key is None or dated_key.lower() != author.lower()) and dated_key not in flagged:  # once per entry
                flagged.add(dated_key)
                out.append((number, f"this line is in the entry for `{dated_key}`, not the pull request author (`{author}`); people declare their own affiliation, so ask them to open this pull request"))
        if number not in added or section not in COMPANY_SECTIONS or not line.strip() or line.lstrip().startswith("#"):
            continue
        entry = parse_entry(line)
        if entry is None:
            out.append((number, f"this line is not a one-line entry; {UNSUPPORTED}"))
            continue
        key, company, comment = entry
        if author and section == "login_overrides" and key.lower() != author.lower():
            out.append((number, f"`{key}` is not the pull request author (`{author}`); people declare their own affiliation, so ask them to open this pull request"))
        if section in NEEDS_COMMENT and not comment:
            out.append((number, f"`{key}` needs a comment after the company saying who the person is, e.g. `# Mona Lisa Octocat`"))
        spelled = known.get(aggregate.company_key(company)) if company else None
        if spelled and spelled != company:
            out.append((number, f"`{company}` is already spelled `{spelled}` in the config; use that spelling"))
    return out



def opt_out_problems(new_text, added, author=None, on_request=False):
    """[(line number, message)] for how the `opt_out` list is written: one `- login` per line. Whose login it is, is checked
    on the parsed file by `parsed_problems`, because YAML has spellings the line patterns do not see."""
    out, section = [], None
    for number, line in enumerate(new_text.splitlines(), 1):
        top = re.match(r"^[\"']?([A-Za-z_]+)[\"']?\s*:(.*)$", line)
        if top:
            section = top[1]
            rest = top[2].strip()
            if number in added and section == "opt_out" and rest and not rest.startswith("#") and rest != "[]":
                out.append((number, "`opt_out` is written inline; write one `- login` line per person"))
            continue
        if number not in added or section != "opt_out" or not line.strip() or line.lstrip().startswith("#"):
            continue
        if not re.match(r"^\s*-\s+[\"']?([^\s#\"']+)[\"']?\s*(?:#.*)?$", line):
            out.append((number, "this line is not a one-line `- login` item"))
    return out


def parsed_logins(text):
    """{section: lowercase logins} as the aggregator will read the file, whatever way the YAML spells the key."""
    data = yaml.safe_load(text) or {}
    low = lambda items: {str(x).lower() for x in items}  # noqa: E731
    return {"opt_out": low(data.get("opt_out") or []), "login_overrides": low((data.get("login_overrides") or {}).keys()),
            "dated_affiliations": low((data.get("dated_affiliations") or {}).keys())}


def line_of(text, login):
    """The first line that mentions the login, or 1 (a key written with an escape has no line that spells it)."""
    return next((n for n, line in enumerate(text.splitlines(), 1) if login in line.lower()), 1)


def parsed_problems(new_text, base_text, author=None, on_request=False, flagged=()):
    """[(line number, message)] for a login a pull request adds to `opt_out`, `login_overrides` or `dated_affiliations` that is not
    the author's own, found by comparing the parsed base and new files. The line checks cannot see a key written as
    `"opt\\u005fout":`, which YAML reads as `opt_out`. A login that `flagged` messages already name is not reported twice."""
    new, old, out = parsed_logins(new_text), parsed_logins(base_text), []
    for section in new:
        for login in sorted(new[section] - old[section]):
            if not author or login == author.lower() or (section == "opt_out" and on_request) or any(f"`{login}`" in m.lower() for _, m in flagged):
                continue
            how = "people opt themselves out, so ask them to open this pull request, or to ask in an issue and have a maintainer label this pull request `opt-out-on-request`" if section == "opt_out" \
                else "people declare their own affiliation, so ask them to open this pull request"
            out.append((line_of(new_text, login), f"`{login}` is added to `{section}` but is not the pull request author (`{author}`); {how}"))
    return out


def leftover_problems(new_text):
    """[(line number, message)] for each `login_overrides` or `dated_affiliations` entry of a login that is under `opt_out`.

    Opting out already stops such an entry being used, but it would keep naming the person (and, for dated entries, their emails)."""
    now = parsed_logins(new_text)
    return [(line_of(new_text, login), f"`{login}` is under `opt_out`, so remove its `{section}` entry too; an opted-out person is not named anywhere else in the file")
            for section in ("login_overrides", "dated_affiliations") for login in sorted(now[section] & now["opt_out"])]


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True, help="the branch the pull request goes into, e.g. origin/main")
    ap.add_argument("--on-request", action="store_true", help="a maintainer is adding an opt_out login at that person's request (label opt-out-on-request)")
    ap.add_argument("--author", help="the pull request author's GitHub login; added logins must be their own")
    a = ap.parse_args()
    fork = git("merge-base", a.base, "HEAD").strip()
    base_text = git("show", f"{fork}:{CONFIG}")
    diff = git("diff", "-U0", fork, "--", CONFIG)
    text, added = (ROOT / CONFIG).read_text(encoding="utf-8"), added_line_numbers(diff)
    found = problems(text, base_text, added, a.author) + opt_out_problems(text, added, a.author, a.on_request)
    found += parsed_problems(text, base_text, a.author, a.on_request, found) + leftover_problems(text)
    for number, message in found:
        print(f"::error file={CONFIG},line={number}::{message}")
    print(f"{len(found)} problem(s) in the lines added to {CONFIG}" if found else f"the lines added to {CONFIG} are fine")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
