# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Read employers over time: from config/affiliations.yml (`dated_affiliations`) and from CNCF gitdm's files, which
are written like this (parse() reads them):

    login: alice!old.com, alice@new.com
    <TAB>Intel from 2018-01-01 until 2023-03-01
    <TAB>NVIDIA from 2023-03-01

One entry per person, found by GitHub login (or by one of the listed emails for commits that carry no login). Each
employer line has an optional `from` date (inclusive) and `until` date (exclusive); a line with neither is always true.
`!` stands for `@` in emails, as in gitdm. Lines starting with `#` are comments.
"""
import re
from datetime import datetime, timezone
from pathlib import Path

PERIOD = re.compile(r"^(?P<company>.+?)(?:\s+from\s+(?P<start>\d{4}-\d\d-\d\d))?(?:\s+until\s+(?P<end>\d{4}-\d\d-\d\d))?$")
NOT_EMPLOYERS = {"", "independent", "notfound", "unknown", "(unknown)", "self", "none"}  # gitdm's words for "no employer"


def parse(text):
    """[{"login", "emails", "periods": [{"company", "start", "end"}]}] from the text of one file."""
    entries, cur = [], None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] not in " \t":
            login, _, rest = line.partition(":")
            emails = [e.strip().lower().replace("!", "@") for e in rest.split(",") if e.strip()]
            cur = {"login": login.strip().rstrip("*"), "emails": emails, "periods": []}
            entries.append(cur)
        elif cur is not None:
            m = PERIOD.match(line.strip())
            cur["periods"].append({"company": m["company"].strip(), "start": m["start"], "end": m["end"]})
    return entries


class Affiliations:
    """Entries by lowercase login and by lowercase email."""

    def __init__(self):
        self.by_login, self.by_email = {}, {}

    def add(self, entries):
        for e in entries:
            self.by_login[e["login"].lower()] = e
            for em in e["emails"]:
                self.by_email.setdefault(em, e)

    def __bool__(self):
        return bool(self.by_login)

    def find(self, login, emails=()):
        """The entry for this login. Emails are only for contributions that carry no login: a login that is not listed
        has no match, so another person's email cannot give it their employer."""
        if login:
            return self.by_login.get(login.lower())
        return next((self.by_email[x.lower()] for x in emails if x.lower() in self.by_email), None)


def from_mapping(raw, where="dated_affiliations"):
    """Entries from the YAML form: {login: {emails: [...], employers: [{company, from, until}]}}. Same shape as parse()."""
    entries = []
    for login, v in (raw or {}).items():
        v = v or {}
        extra = set(v) - {"emails", "employers"}
        if extra or not v.get("employers"):
            raise SystemExit(f"{where}: {login} needs `employers` (and may have `emails`), not {sorted(extra) or 'nothing'}")
        periods = []
        for x in v["employers"]:
            bad = set(x) - {"company", "from", "until"}
            if bad or not x.get("company"):
                raise SystemExit(f"{where}: {login}: each employer needs `company` and may have `from` and `until`, not {sorted(bad) or 'nothing'}")
            dates = {k: str(x[k]) if x.get(k) is not None else None for k in ("from", "until")}  # YAML reads 2023-03-01 as a date
            for k, d in dates.items():
                if d is not None:
                    try:
                        if not re.fullmatch(r"\d{4}-\d\d-\d\d", d):  # strptime accepts 2026-6-1, which sorts wrongly as text
                            raise ValueError(d)
                        datetime.strptime(d, "%Y-%m-%d")
                    except ValueError:
                        raise SystemExit(f"{where}: {login}: `{k}: {d}` is not a date written YYYY-MM-DD")
            periods.append({"company": str(x["company"]).strip(), "start": dates["from"], "end": dates["until"]})
        entries.append({"login": str(login), "emails": [str(e).strip().lower() for e in v.get("emails") or []], "periods": periods})
    return entries


def load(paths):
    out = Affiliations()
    for p in paths:
        if p and Path(p).is_file():
            out.add(parse(Path(p).read_text(encoding="utf-8", errors="replace")))
    return out


def load_dir(directory):
    """Every developers_affiliations*.txt in a directory (gitdm splits its data over several files)."""
    d = Path(directory) if directory else None
    return load(sorted(d.glob("developers_affiliations*.txt"))) if d and d.is_dir() else Affiliations()


def company_on(periods, day):
    """The employer on a date ("YYYY-MM-DD"), or None when none of the lines covers it or it says "no employer"."""
    covering = [p for p in periods if (p["start"] is None or p["start"] <= day) and (p["end"] is None or day < p["end"])]
    hit = max(covering, key=lambda p: p["start"] or "") if covering else None  # overlapping lines: the one that started last
    return None if hit is None or hit["company"].lower() in NOT_EMPLOYERS else hit["company"]


NO_EMPLOYER = ""  # current_company's answer when a line covers today and says "no employer" (Independent)


def current_company(periods, today=None):
    """The employer today; NO_EMPLOYER when a line covers today and says there is none; None when no line covers today
    and no employer has started yet. When no line covers today (the last one has ended), the most recent real employer
    that has started."""
    today = today or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    covering = [p for p in periods if (p["start"] is None or p["start"] <= today) and (p["end"] is None or today < p["end"])]
    if covering:
        c = company_on(periods, today)
        return c if c else NO_EMPLOYER
    started = [p for p in periods if (p["start"] is None or p["start"] <= today) and p["company"].lower() not in NOT_EMPLOYERS]
    return max(started, key=lambda p: p["start"] or "")["company"] if started else None  # latest start, whatever order the entry lists them in
