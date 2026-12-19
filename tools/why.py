#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Say why a GitHub login shows the company it does, and what would change it.

    python3 tools/why.py octocat other-login [--data path/to/data.json]

Reads the published data.json (open the dashboard's /data.json in a browser and save it, or use the one the collector wrote to
site/data.json). It only reads what the dashboard already has: the company, the signal that decided it, and the counts.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SIGNALS = {
    "manual": "the person declared it in their own pull request",
    "dated": "the person declared their employers, with dates, in their own pull request",
    "email": "the domain of an email on their commits",
    "signoff": "the domain of a Signed-off-by email",
    "profile_email": "the domain of the public email on their GitHub profile",
    "org": "their public membership of a company's GitHub org",
    "profile": "the company typed on their GitHub profile (the weakest signal)",
}

HOW = [
    "Commit, or sign off, with a company email. It only counts once its domain is mapped in email_domains: propose it (docs/affiliation.md#mapping-a-company-domain).",
    "Show the company email as the public email on their GitHub profile (Settings, Public email; it must be verified). The domain must be mapped in email_domains too.",
    "Make their membership of the company's GitHub org public (the org's People page, visibility Public). The org must be listed in org_companies, which a pull request can add.",
    "Declare it in their own pull request (docs/affiliation.md#declaring-your-affiliation).",
]


def explain(login, data):
    """Lines saying why `login` shows the company it does."""
    who = next((c for c in data.get("contributors", []) if (c.get("login") or "").lower() == login.lower()), None)
    if who is None:
        excluded = {str(e.get("login")).lower() for e in data.get("excluded", []) if isinstance(e, dict) and e.get("is_login", True) and e.get("login")}  # an unlinked commit author is stored by name, not login
        if login.lower() in excluded:
            return [f"{login}: excluded (a bot, service account or similar), so not counted."]
        return [f"{login}: not in the data. No activity in the tracked repositories yet, or the person asked to be left out."]
    company, source = who["company"], who["source"]
    lines = [f"{login}: {company}"]
    if source == "unknown":
        lines.append("  No signal names a company. To change that, any one of:")
        lines += [f"  - {h}" for h in HOW]
        return lines
    if source == "dated":  # a dated declaration overrides every email and org signal
        if company.startswith("Unaffiliated"):  # today's period is Independent: no employer
            what = "In this data they declared no employer (Independent) in dated_affiliations"
        else:
            what = f"In this data they declared {company} as their employer in dated_affiliations"
        return [*lines, f"  {what}, and that overrides every email and org signal.",
                "  To change it, they edit their entry in their own pull request (docs/affiliation.md#employers-over-time)."]
    lines.append(f"  Decided by {SIGNALS.get(source, source)}.")
    if source == "profile":
        lines.append("  A company email, a public org membership or a declaration would override it.")
    if company == "Run:ai" and source == "profile":
        lines.append("  Run:ai is its own company here. Public membership of the nvidia or dsx-ai-factory GitHub org shows them as NVIDIA, unless a stronger signal (a company email or a declaration) names another company.")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("logins", nargs="+")
    ap.add_argument("--data", default=str(ROOT / "site" / "data.json"), help="path to data.json (default site/data.json)")
    args = ap.parse_args(argv)
    path = Path(args.data)
    if not path.exists():
        print(f"{path} not found. Save the dashboard's /data.json there, or pass --data.", file=sys.stderr)
        return 2
    data = json.loads(path.read_text())
    for login in args.logins:
        print("\n".join(explain(login, data)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
