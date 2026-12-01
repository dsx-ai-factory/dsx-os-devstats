#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Turn an "Affiliation request" issue (.github/ISSUE_TEMPLATE/affiliation.yml) into edits of config/affiliations.yml.

    python3 tools/affiliation_request.py --issue 12 --body-file body.txt --report report.md --changed changed.txt

The workflow .github/workflows/affiliation.yml runs this on a new issue, commits the edit to a branch and opens a pull request
that a maintainer reviews. The issue text is untrusted: nothing in it is run, logins and domains are checked against a strict
pattern, and the company name is written as a quoted YAML string when it is not plain text. The config is edited as text, so its
comments and order stay as they are.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "collector"))
import aggregate  # noqa: E402

MAX_LOGINS = 300
LOGIN_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")  # a GitHub login
DOMAIN_RE = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+")
NO_RESPONSE = "_No response_"  # what GitHub writes for an empty optional field


def parse_issue(body):
    """{field label: text} from the markdown GitHub makes of an issue form ("### Label", a blank line, the answer)."""
    fields, label, lines = {}, None, []
    for line in body.replace("\r\n", "\n").split("\n"):
        if line.startswith("### "):
            if label is not None:
                fields[label] = "\n".join(lines).strip()
            label, lines = line[4:].strip(), []
        elif label is not None:
            lines.append(line)
    if label is not None:
        fields[label] = "\n".join(lines).strip()
    return {k: ("" if v == NO_RESPONSE else v) for k, v in fields.items()}


def split_logins(text):
    """Logins from free text: separated by lines, spaces or commas, with an optional @ or github.com/ in front. Returns (logins, rejected)."""
    seen, logins, rejected = set(), [], []
    for token in re.split(r"[\s,;]+", text):
        token = re.sub(r"^(?:https?://)?(?:www\.)?github\.com/", "", token.strip()).strip("/").lstrip("@")
        if not token:
            continue
        if not LOGIN_RE.fullmatch(token):
            rejected.append(token)
        elif token.lower() not in seen:
            seen.add(token.lower())
            logins.append(token)
    return logins, rejected


def split_domains(text):
    seen, domains, rejected = set(), [], []
    for token in re.split(r"[\s,;]+", text.lower()):
        token = token.strip().lstrip("@")
        if not token:
            continue
        if not DOMAIN_RE.fullmatch(token):
            rejected.append(token)
        elif token not in seen:
            seen.add(token)
            domains.append(token)
    return domains, rejected


def canonical_company(name, cfg):
    """The spelling the config already uses for this company (so "fireworks ai inc" joins "Fireworks AI"), else the name as typed."""
    name = re.sub(r"\s+", " ", name).strip()
    name = aggregate.apply_alias(name, cfg)
    return aggregate.configured_names(cfg).get(aggregate.company_key(name), name)


def scalar(text, key=False):
    """`text` as a YAML scalar: plain when YAML reads it back unchanged as a string, else double-quoted."""
    doc = f"{text}: 1" if key else f"- {text}"
    try:
        back = yaml.safe_load(doc)
        plain = (back == {text: 1}) if key else (back == [text])
    except yaml.YAMLError:
        plain = False
    return text if plain and " #" not in text and not text.startswith(("#", "&", "*", "!", "|", ">", "%", "@", "`")) else json.dumps(text, ensure_ascii=False)


def comment_text(text):
    return re.sub(r"\s+", " ", text.replace("#", "")).strip()[:60]


def add_to_block(text, key, entries):
    """Insert `entries` (lines) after the last line of the top-level block `key:` of the YAML in `text`, leaving everything else as it is."""
    lines = text.split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith(f"{key}:"))
    end = start
    for i in range(start + 1, len(lines)):
        if lines[i].strip() and not lines[i].startswith((" ", "-", "#")):
            break
        if lines[i].startswith((" ", "-")) and lines[i].strip():  # a comment in the first column belongs to what follows
            end = i
    return "\n".join(lines[: end + 1] + entries + lines[end + 1 :])


def plan(request, cfg, issue, lookup):
    """Decide what the request changes. `lookup(login)` gives (login as GitHub spells it, name or None), or None when there is no such account.
    Returns a dict: company, logins and domains to add (as ready-made config lines), and the ones skipped, with the reason."""
    out = {"error": None, "company": None, "login_lines": [], "domain_lines": [], "added": [], "already": [], "conflicts": [],
           "not_found": [], "rejected": [], "domains_added": [], "domains_already": [], "domains_conflicts": [], "domains_rejected": []}
    company = canonical_company(request.get("Company", ""), cfg)
    if not company or len(company) > 80 or "\n" in company:
        out["error"] = "The company name is missing or longer than 80 characters."
        return out
    if "[x]" not in request.get("Consent", "").lower():
        out["error"] = "The consent box is not ticked."
        return out
    out["company"] = company
    logins, out["rejected"] = split_logins(request.get("GitHub logins", ""))
    domains, out["domains_rejected"] = split_domains(request.get("Email domains", ""))
    if len(logins) > MAX_LOGINS:
        out["error"] = f"At most {MAX_LOGINS} logins per request; this has {len(logins)}."
        return out
    if not logins and not domains:
        out["error"] = "No GitHub login or email domain was given."
        return out
    key = aggregate.company_key
    have = {k.lower(): v for k, v in (cfg.get("login_overrides") or {}).items()}
    dated = {str(k).lower().rstrip("*") for k in (cfg.get("dated_affiliations") or {})}
    for given in logins:
        found = lookup(given)
        if found is None:
            out["not_found"].append(given)
            continue
        login, name = found
        current = have.get(login.lower())
        if current is not None:
            (out["already"] if key(current) == key(company) else out["conflicts"]).append((login, current))
        elif login.lower() in dated:
            out["conflicts"].append((login, "a dated entry"))
        else:
            who = comment_text(name) if name else f"{login} (no public name on GitHub)"
            out["login_lines"].append(f"  {scalar(login, key=True)}: {scalar(company)}  # {who}, self-declared in #{issue}")
            out["added"].append((login, name))
            have[login.lower()] = company
    free = set(cfg.get("free_email_domains") or [])
    mapped = {k.lower(): v for k, v in cfg["email_domains"].items()}
    for domain in domains:
        if domain in free:
            out["domains_rejected"].append(f"{domain} (personal mail)")
        elif domain in mapped:
            (out["domains_already"] if key(mapped[domain]) == key(company) else out["domains_conflicts"]).append((domain, mapped[domain]))
        else:
            out["domain_lines"].append(f"  {scalar(domain, key=True)}: {scalar(company)}")
            out["domains_added"].append(domain)
    return out


def apply(text, result):
    if result["login_lines"]:
        text = add_to_block(text, "login_overrides", result["login_lines"])
    if result["domain_lines"]:
        text = add_to_block(text, "email_domains", result["domain_lines"])
    return text


def cell(text):
    """A value from the issue made safe for a markdown table: no pipes or line breaks, and no @mention."""
    return str(text).replace("|", "\\|").replace("\n", " ").replace("@", "@\u200b")


def report(result, issue):
    if result["error"]:
        return f"No change was made for #{issue}: {result['error']} Edit the issue and I'll look again, or ask a maintainer."
    out = [f"Request for **{cell(result['company'])}** (#{issue})."]
    if result["added"]:
        out += ["", f"**{len(result['added'])} to add**", "", "| Login | Name on GitHub |", "|---|---|"]
        out += [f"| {cell(l)} | {cell(n or 'none')} |" for l, n in result["added"]]
    if result["domains_added"]:
        out += ["", "**Email domains to add:** " + ", ".join(f"`{cell(d)}`" for d in result["domains_added"])]
    for title, rows, fmt in (
        ("Already attributed to this company", result["already"], lambda r: f"{cell(r[0])}"),
        ("Attributed to another company: left as it is, a maintainer decides", result["conflicts"], lambda r: f"{cell(r[0])} is {cell(r[1])}"),
        ("No such GitHub account", result["not_found"], lambda r: cell(r)),
        ("Not a GitHub login", result["rejected"], lambda r: cell(r)),
        ("Domains already mapped to this company", result["domains_already"], lambda r: cell(r[0])),
        ("Domains mapped to another company: left as it is, a maintainer decides", result["domains_conflicts"], lambda r: f"{cell(r[0])} is {cell(r[1])}"),
        ("Domains not used", result["domains_rejected"], lambda r: cell(r)),
    ):
        if rows:
            out += ["", f"**{title}:** " + ", ".join(fmt(r) for r in rows)]
    if not (result["added"] or result["domains_added"]):
        out += ["", "Nothing to change, so no pull request was opened."]
    return "\n".join(out)


def github_lookup(login):
    """(login, name) from the GitHub API through the gh CLI, or None when the account does not exist."""
    run = subprocess.run(["gh", "api", f"users/{login}", "--jq", "[.login, .name]"], capture_output=True, text=True)
    if run.returncode != 0:
        return None
    ident, name = json.loads(run.stdout)
    return ident, name


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--issue", required=True, type=int)
    ap.add_argument("--body-file", required=True)
    ap.add_argument("--config", default=str(ROOT / "config" / "affiliations.yml"))
    ap.add_argument("--report", required=True, help="where to write the markdown comment for the issue")
    ap.add_argument("--changed", required=True, help="a file that gets `true` when the config changed, else `false`")
    a = ap.parse_args()
    path = Path(a.config)
    cfg = aggregate.load_cfg(path)
    result = plan(parse_issue(Path(a.body_file).read_text(encoding="utf-8")), cfg, a.issue, github_lookup)
    new = apply(path.read_text(encoding="utf-8"), result)
    changed = new != path.read_text(encoding="utf-8")
    if changed:
        path.write_text(new, encoding="utf-8")
    Path(a.report).write_text(report(result, a.issue), encoding="utf-8")
    Path(a.changed).write_text("true" if changed else "false")
    print(report(result, a.issue))


if __name__ == "__main__":
    main()
