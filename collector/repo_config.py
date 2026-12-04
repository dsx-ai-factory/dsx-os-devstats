# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Reading the `start:` date and the `repos:` list of config/repos.yml, shared by the collector and the aggregator.

A repo is a plain name (`owner/name`, collected from the top-level `start:`) or `{repo: owner/name, start: YYYY-MM-DD}`, which
collects that repo from its own date."""
import re
from datetime import datetime


def parse_date(value, where):
    """`value` as a YYYY-MM-DD string. YAML reads an unquoted 2025-01-01 as a date, so a date object is accepted too."""
    text = value.isoformat() if hasattr(value, "isoformat") else str(value)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise SystemExit(f"{where}: `{text}` is not a date like 2025-01-01")
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        raise SystemExit(f"{where}: `{text}` is not a real date")
    return text


def repo_entries(cfg, where="config/repos.yml"):
    """[(owner/name, start or None)] for the `repos:` of a loaded config, in order. None means the top-level start applies.

    Stops on an entry that is neither a name nor `{repo, start}`, an unknown key, a bad date, or a repo listed twice."""
    out, seen = [], set()
    for item in cfg.get("repos") or []:
        if isinstance(item, str):
            name, start = item, None
        elif isinstance(item, dict) and isinstance(item.get("repo"), str) and set(item) <= {"repo", "start"}:
            name = item["repo"]
            start = parse_date(item["start"], f"{where}: start of {name}") if item.get("start") is not None else None
        else:
            raise SystemExit(f"{where}: a repo is `owner/name` or `{{repo: owner/name, start: YYYY-MM-DD}}`, not {item!r}")
        if name.lower() in seen:
            raise SystemExit(f"{where}: {name} is listed twice")
        seen.add(name.lower())
        out.append((name, start))
    return out
