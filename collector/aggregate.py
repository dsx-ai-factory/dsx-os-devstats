#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Turn raw GitHub data (data/raw) into site/data.json with per-company and per-contributor stats."""
import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

import affiliation_file
import repo_config
import locations as places

UNKNOWN = "Unaffiliated / Unknown"
KINDS = ("commit", "pr", "issue", "pr_comment", "issue_comment")
FIELD = {"commit": "commits", "pr": "prs", "issue": "issues", "pr_comment": "pr_comments", "issue_comment": "issue_comments"}
DEFAULT_COUNTED = ("commit", "pr", "issue", "pr_comment", "issue_comment")  # "commit" means direct commits only: a PR's own commit counts as the PR


def load_metrics(path):
    """Return (counted types, exclude_self_comments) from config/metrics.yml."""
    raw = yaml.safe_load(Path(path).read_text())
    counted = tuple(raw["counted"])
    unknown = set(counted) - set(KINDS)
    if unknown:
        raise SystemExit(f"{path}: unknown contribution types {sorted(unknown)}; allowed: {list(KINDS)}")
    return counted, bool(raw.get("exclude_self_comments", True))




DEFAULT_TIERS = [{"name": "Drive-by", "max": 2}, {"name": "Regular", "max": 10}, {"name": "Core"}]
SCHEMA_VERSION = 1  # the format of data.json (docs/schema.md); raise it when a change would break a reader
UNMAPPED_DOMAINS = 200  # how many unmapped email domains data.json lists, most common first; the log shows the top 25


def build_tiers(raw, where="tiers"):
    """[{name, min, max}] from [{name, max}] (max is None for the last tier); tiers split contributors by contributions in the window."""
    out, low = [], 1
    for i, t in enumerate(raw):
        high = t.get("max")
        if (high is None) != (i == len(raw) - 1) or (high is not None and high < low):
            raise SystemExit(f"{where}: tiers need ascending `max` values, and only the last tier has none")
        out.append({"name": t["name"], "min": low, "max": high})
        low = (high or 0) + 1
    return out


def load_tiers(path):
    return build_tiers((yaml.safe_load(Path(path).read_text()) or {}).get("tiers") or DEFAULT_TIERS, path)


class UniqueKeyLoader(yaml.SafeLoader):
    """safe_load keeps the last of two equal keys without a word, so a second `login_overrides` line for a login could leave
    the old company in force. Stop on it instead."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":  # `<<: *anchor`: the base class flattens it
                continue
            key = self.construct_object(key_node, deep=True)
            if key in seen:
                raise SystemExit(f"config: `{key}` appears twice in one section (line {key_node.start_mark.line + 1}); edit the existing line")
            seen.add(key)
        return super().construct_mapping(node, deep)


def load_cfg(path):
    cfg = yaml.load(Path(path).read_text(), Loader=UniqueKeyLoader)
    overrides = {}
    for login, company in (cfg.get("login_overrides") or {}).items():
        if not isinstance(login, str):  # `0123` is read as the number 83 and would match another person's login
            raise SystemExit(f"config: login_overrides key {login!r} is not text; put the login in quotes")
        if str(login).lower() in overrides:  # GitHub logins are not case sensitive
            raise SystemExit(f"config: login_overrides lists `{login}` twice, differing only in capitalisation; edit the existing line")
        overrides[str(login).lower()] = company
    cfg["login_overrides"] = overrides
    opt_out = cfg.get("opt_out") or []
    if not isinstance(opt_out, list) or not all(isinstance(x, str) for x in opt_out):  # `0123` is read as a number and would match another person's login
        raise SystemExit("config: opt_out is a list of GitHub logins, each in quotes if it is only digits")
    cfg["opt_out"] = {x.lower() for x in opt_out}  # GitHub logins are not case sensitive
    cfg["company_aliases"] = {k.lower(): v for k, v in cfg["company_aliases"].items()}
    cfg["org_companies"] = {k.lower(): v for k, v in cfg.get("org_companies", {}).items()}
    cfg.setdefault("free_email_domains", [])
    root = Path(path).resolve().parent.parent  # the repository root: paths in the config are relative to it
    cfg["dated"] = affiliation_file.Affiliations()
    cfg["dated"].add(affiliation_file.from_mapping(cfg.get("dated_affiliations")))
    # accounts that are not people, by lowercase login: bots, CI/service accounts with ordinary-looking names, deleted accounts, unlinked commit authors
    cfg["excluded"] = {**{b.lower(): "bot" for b in cfg.get("bots", [])},
                       **{b.lower(): "service account" for b in cfg.get("service_accounts", [])},
                       **{b.lower(): "deleted account" for b in cfg.get("deleted_accounts", [])},
                       **{b.lower(): "unlinked email" for b in cfg.get("unlinked_authors", [])}}
    names = [*cfg["internal_companies"], *cfg["email_domains"].values(), *cfg["org_companies"].values(), *cfg["company_aliases"].values()]
    cfg["canonical"] = {n.lower(): n for n in names}  # "Nvidia" / "NVIDIA " in a profile -> "NVIDIA"
    # profile text that says what someone does or did, not who employs them ("Unemployed", "Independent", "Formerly @x")
    cfg["non_company_re"] = re.compile("|".join(f"(?:{p})" for p in cfg.get("non_companies", [])), re.I) if cfg.get("non_companies") else None
    return cfg


LEGAL_FORMS = {"inc", "incorporated", "llc", "ltd", "limited", "corp", "corporation", "co", "company", "gmbh", "plc", "pvt", "ag", "bv", "sa", "srl", "lp"}


def company_key(name):
    """What two spellings of one company have in common: "Red Hat, Inc." and "red hat" both give "red hat"."""
    words = [w for w in re.sub(r"[\W_]+", " ", name.casefold()).split() if w not in LEGAL_FORMS]  # \W keeps letters and digits of any script
    return " ".join(words) or name.casefold()


def configured_names(cfg):
    """{company key: the name the config uses}. If the config spells one company two ways, an internal company wins, then the first alphabetically."""
    internal, by_key = set(cfg["internal_companies"]), {}
    for name in sorted(set(cfg["canonical"].values()), key=lambda n: (n not in internal, n)):
        by_key.setdefault(company_key(name), name)
    return by_key


def apply_alias(company, cfg):
    """The brand spelling `company_aliases` gives for a company name, whichever signal it came from. An alias written
    with the leading @ ("@nvidia") is tried first, then the name without it, as for a profile."""
    aliases = cfg["company_aliases"]
    text = company.strip()
    return aliases.get(text.lower()) or aliases.get(text.lstrip("@").strip().lower()) or company


def merge_variants(counts, cfg):
    """{spelling: spelling to use} for companies written several ways, from a Counter of how many people use each spelling.
    A name the config uses wins, even when nobody writes it that way and even when only one variant is seen;
    otherwise the most common spelling, then the first mixed-case one alphabetically."""
    groups, config = defaultdict(list), configured_names(cfg)
    for name in counts:
        if name != UNKNOWN:
            groups[company_key(name)].append(name)
    rename = {}
    for key, names in groups.items():
        if key in config:
            best = config[key]
        elif len(names) > 1:
            best = min(names, key=lambda n: (-counts[n], n == n.lower() or n == n.upper(), n))
        else:
            continue
        rename.update({n: best for n in names if n != best})
    return rename


def is_bot(login, name, cfg):
    s = (login or name or "").lower()
    return s.endswith("[bot]") or s.removesuffix("[bot]") in cfg["excluded"]


def excluded_kind(login, cfg):
    s = login.lower()
    return "bot" if s.endswith("[bot]") else cfg["excluded"].get(s, "bot")


def company_of_domain(domain, mapping):
    """Company for a domain, or for its nearest mapped parent (a host under nvidia.com counts as nvidia.com)."""
    parts = domain.lower().split(".")
    for i in range(len(parts) - 1):
        company = mapping.get(".".join(parts[i:]))
        if company:
            return company
    return None


def _domain_company(emails, cfg):
    """Company for the most recently used email whose domain is mapped (people change employers)."""
    for e, _ in sorted(emails.items(), key=lambda kv: kv[1], reverse=True):
        company = company_of_domain(e.split("@")[-1], cfg["email_domains"])
        if company:
            return company
    return None


def _profile_company(text, cfg):
    """(company, "profile") from the company the person typed on their GitHub profile, else (UNKNOWN, "unknown").
    Text that is not an employer ("Unemployed") is skipped, and so is any text that names an internal company ("NVIDIA", "Formerly NVIDIA", "NVIDIA-AI-IOT"):
    this field is not verified, so it never makes someone NVIDIA. NVIDIA comes from a company email, a declaration or NVIDIA org membership."""
    text = (text or "").strip()
    if not text or (cfg.get("non_company_re") and cfg["non_company_re"].search(text)):
        return UNKNOWN, "unknown"
    key = text.lstrip("@").strip().lower()
    name = cfg["company_aliases"].get(text.lower()) or cfg["company_aliases"].get(key) or cfg["canonical"].get(key) or text.lstrip("@").strip()
    if not name or any(i.lower() in f"{key} {name}".lower() for i in cfg["internal_companies"]):  # an internal company named anywhere in the text
        return UNKNOWN, "unknown"
    return name, "profile"


def resolve_company(login, p, profile, cfg):
    """Return (company, source). Sources, strongest first: manual, dated (both declared in a pull request), email, signoff, profile_email (a company address shown on their GitHub profile), org (public membership of a mapped GitHub org), profile (the company the person typed on their own GitHub profile, never NVIDIA)."""
    entry = cfg["dated"].find(login, p["emails"])  # a hand-written entry with dates; p["history"] keeps the periods whichever signal wins
    if entry:
        p["history"] = entry["periods"]
    if login and login.lower() in cfg["login_overrides"]:
        return cfg["login_overrides"][login.lower()], "manual"
    if entry:
        company = affiliation_file.current_company(entry["periods"], cfg.get("today"))
        if company is not None:  # today's employer, or "Independent": the entry says so, so weaker signals do not override it
            return company or UNKNOWN, "dated"
    company = _domain_company(p["emails"], cfg)
    if company:
        return company, "email"
    company = _domain_company(p["signoffs"], cfg)
    if company:
        return company, "signoff"
    company = _domain_company({profile["email"]: ""} if profile.get("email") else {}, cfg)  # the email shown on their GitHub profile
    if company:
        return company, "profile_email"
    for org in profile.get("orgs", []):
        company = cfg["org_companies"].get(org.lower())
        if company:
            return company, "org"
    return _profile_company(profile.get("company"), cfg)


RECENT_HOURS = 48  # events newer than this keep their timestamp so the page can answer "last 24 hours" exactly


def recent_events(events, person_idx, repo_idx, as_of, hours=RECENT_HOURS):
    """[contributor index, repo index, "YYYY-MM-DDTHH:MM", kind index] for events within `hours` before `as_of` (ISO, UTC)."""
    cutoff = (datetime.strptime(as_of, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return sorted(([person_idx[key], repo_idx[repo], ts[:16], KINDS.index(kind)] for key, kind, repo, ts, _ in events if ts >= cutoff),
                  key=lambda e: e[2])


def recent_merged(merged, person_idx, repo_idx, as_of, hours=RECENT_HOURS):
    """[contributor index, repo index, "YYYY-MM-DDTHH:MM"] for PRs merged within `hours` before `as_of` (ISO, UTC)."""
    cutoff = (datetime.strptime(as_of, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return sorted(([person_idx[key], repo_idx[repo], ts[:16]] for key, repo, ts in merged if ts >= cutoff), key=lambda e: e[2])


def pr_timeline(pr_log, person_idx, repo_idx):
    """PRs for the responsiveness view, small: {"base": ISO, "rows": [[contributor, repo, opened, state, merge, reply]], "open": [[repo, number, title, url]]}.

    Times are minutes after `base` (the earliest PR). state is 0 open, 1 merged, 2 closed without a merge; merge and reply are the minutes
    from opening to the merge and to the first reply, or -1. The 7th item is the PR's number (for its link, and to find an open PR's title in `open`).
    """
    if not pr_log:
        return {"base": None, "rows": [], "open": []}
    parse = lambda ts: datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)  # noqa: E731
    base = min(parse(p[5]) for p in pr_log).replace(hour=0, minute=0, second=0)
    mins = lambda ts: int((parse(ts) - base).total_seconds() // 60)  # noqa: E731
    rows, opened = [], []
    for key, repo, number, title, url, created, state, merged_at, reply in sorted(pr_log, key=lambda p: p[5]):
        t0 = mins(created)
        status = 1 if merged_at else 0 if state == "open" else 2
        row = [person_idx[key], repo_idx[repo], t0, status, mins(merged_at) - t0 if merged_at else -1, max(0, mins(reply) - t0) if reply else -1, number]
        if status == 0:
            opened.append([repo_idx[repo], number, title, url])
        rows.append(row)
    return {"base": base.strftime("%Y-%m-%dT%H:%M:%SZ"), "rows": rows, "open": opened}


def load_groups(path):
    """The `groups:` of config/repos.yml as [(name, [owner/name, ...])], in the order they are shown.

    Stops on a group name used twice, a repo that is in two groups, a repo that is not in `repos`, or (once groups are used at all) a repo left out.
    """
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    groups = cfg.get("groups") or []
    tracked = {name.lower(): name for name, _ in repo_config.repo_entries(cfg, str(path))}
    placed, out, names = {}, [], set()
    for g in groups:
        if g["name"].lower() in names:
            raise SystemExit(f"{path}: there are two groups named '{g['name']}'")
        names.add(g["name"].lower())
        for r in g.get("repos") or []:
            if r.lower() not in tracked:
                raise SystemExit(f"{path}: group '{g['name']}' lists {r}, which is not in `repos`")
            if r.lower() in placed:
                raise SystemExit(f"{path}: {r} is in both '{placed[r.lower()]}' and '{g['name']}'")
            placed[r.lower()] = g["name"]
        out.append((g["name"], list(g.get("repos") or [])))
    left_out = [r for k, r in tracked.items() if k not in placed]
    if groups and left_out:
        raise SystemExit(f"{path}: not in any group: {', '.join(left_out)}")
    return out


def aggregate(raw_dir, cfg, counted=DEFAULT_COUNTED, exclude_self_comments=True, tiers=None, groups=None, locations=None):
    raw = Path(raw_dir)
    if not (raw / "repos.json").exists():
        raise SystemExit(f"no collected data in {raw}: run `python3 devstats.py` (or `--collect-only`) first")
    repos = json.loads((raw / "repos.json").read_text())
    users = json.loads((raw / "users.json").read_text()) if (raw / "users.json").exists() else {}

    extra = defaultdict(lambda: {"emails": {}, "signoffs": {}, "name": None})  # affiliation signals from commits that are not direct
    people = defaultdict(lambda: {**{f: 0 for f in FIELD.values()}, "merged_prs": 0, "repos": set(),
                                  "emails": {}, "signoffs": {}, "first": None, "last": None, "name": None, "login": None})
    events = []  # (person key, kind, repo, timestamp, merged)
    merged_prs = []  # (author key, repo, merged_at): PRs counted by the day they were merged, not opened
    pr_log = []  # (author key, repo, number, title, url, created_at, state, merged_at, first reply by someone else): for responsiveness
    excluded = defaultdict(lambda: {"commits": 0, "prs": 0, "merged_prs": 0, "issues": 0, "comments": 0, "repos": set(), "is_login": False})  # accounts that are not people

    opted = set()  # the opted-out logins that have activity in the data; only their number is published

    def gone(login):
        """True for a person who asked to be left out: nothing of theirs is read, so nothing downstream can show it."""
        if login and login.lower() in cfg["opt_out"]:
            opted.add(login.lower())
            return True
        return False

    def note_excluded(login, field, repo, merged=False, is_login=True):  # is_login: false for a commit author known only by name
        e = excluded[login]
        e["is_login"] = e["is_login"] or is_login
        e[field] += 1
        e["merged_prs"] += merged
        e["repos"].add(repo)
    for r in repos:
        f = raw / f"{r['name']}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        pr_shas = {p["merge_commit_sha"] for p in d["prs"] if p.get("merge_commit_sha")}
        for c in d["commits"]:
            if gone(c["login"]):
                continue
            if is_bot(c["login"], c["name"], cfg):
                note_excluded(c["login"] or c["name"], "commits", r["name"], is_login=bool(c["login"]))
                continue
            key = c["login"] or c["email"] or c["name"]
            # a direct commit is one that is not a PR's squash/merge commit and not a merge; data collected before the
            # flags existed has no "pr" key and counts nothing until the repo is collected again
            direct = "pr" in c and not (c["pr"] or c["merge"] or c["sha"] in pr_shas)
            p = people[key] if direct else extra[key]
            if direct:
                p["login"] = c["login"]
            p["name"] = p["name"] or c["name"]
            for bucket, em in (("emails", [c["email"]]), ("signoffs", c.get("signoffs", []))):
                for e in filter(None, em):
                    p[bucket][e.lower()] = max(p[bucket].get(e.lower(), ""), c["date"])
            if direct:
                events.append((key, "commit", r["name"], c["date"], False))
        for pr in d["prs"]:
            if not pr["login"] or gone(pr["login"]):
                continue
            if is_bot(pr["login"], None, cfg):
                note_excluded(pr["login"], "prs", r["name"], bool(pr["merged_at"]))
                continue
            people[pr["login"]]["login"] = pr["login"]
            for c in pr.get("pr_commits", []):  # the author's commits on an unmerged PR: signals only, never contributions
                x = extra[pr["login"]]
                for bucket, em in (("emails", [c["email"]]), ("signoffs", c.get("signoffs", []))):
                    for e in filter(None, em):
                        x[bucket][e.lower()] = max(x[bucket].get(e.lower(), ""), c["date"] or "")
            events.append((pr["login"], "pr", r["name"], pr["created_at"], bool(pr["merged_at"])))
            if pr["merged_at"]:
                merged_prs.append((pr["login"], r["name"], pr["merged_at"]))
        for i in d.get("issues", []):
            if gone(i["login"]):
                continue
            if i["login"] and is_bot(i["login"], None, cfg):
                note_excluded(i["login"], "issues", r["name"])
            elif i["login"]:
                people[i["login"]]["login"] = i["login"]
                events.append((i["login"], "issue", r["name"], i["created_at"], False))
        author = {("pr", p["number"]): p["login"] for p in d["prs"]}
        author.update({("issue", i["number"]): i["login"] for i in d.get("issues", [])})
        for c in d.get("comments", []):
            if gone(c["login"]):
                continue
            if exclude_self_comments and author.get((c["target"], c["number"])) == c["login"]:
                continue  # replying on your own PR/issue is not engagement with someone else's work
            if c["login"] and is_bot(c["login"], None, cfg):
                note_excluded(c["login"], "comments", r["name"])
            elif c["login"]:
                people[c["login"]]["login"] = c["login"]
                events.append((c["login"], c["target"] + "_comment", r["name"], c["created_at"], False))
        # the first reply to each PR: the earliest comment from someone who is not its author and not a bot (a bare approval leaves no comment)
        reply = {}
        for c in d.get("comments", []):
            if c["target"] != "pr" or not c["login"] or c["login"] == author.get(("pr", c["number"])) or is_bot(c["login"], None, cfg) or gone(c["login"]):
                continue
            if c["number"] not in reply or c["created_at"] < reply[c["number"]]:
                reply[c["number"]] = c["created_at"]
        for pr in d["prs"]:
            if pr["login"] and not is_bot(pr["login"], None, cfg) and not gone(pr["login"]):
                pr_log.append((pr["login"], r["name"], pr["number"], pr.get("title") or "", pr.get("url") or "", pr["created_at"], pr.get("state"), pr["merged_at"], reply.get(pr["number"])))

    for key, x in extra.items():  # the signals of other commits help to find a company, but add nobody who has no activity
        if key in people:
            p = people[key]
            p["name"] = p["name"] or x["name"]
            for bucket in ("emails", "signoffs"):
                for e, ts in x[bucket].items():
                    p[bucket][e] = max(p[bucket].get(e, ""), ts)

    for key, kind, repo, ts, merged in events:
        p = people[key]
        p["repos"].add(repo)
        p["first"] = ts if p["first"] is None else min(p["first"], ts)
        p["last"] = ts if p["last"] is None else max(p["last"], ts)
        p[FIELD[kind]] += 1
        p["merged_prs"] += merged

    internal = set(cfg["internal_companies"])
    contributors = []
    companies = defaultdict(lambda: {**{f: 0 for f in FIELD.values()}, "merged_prs": 0, "contributions": 0, "people": 0, "repos": set()})
    resolved = {}
    for key, p in people.items():
        company, source = resolve_company(p["login"], p, users.get(p["login"] or "", {}), cfg)
        resolved[key] = (apply_alias(company, cfg), source)  # brand spellings apply to every signal, not only the profile
    rename = merge_variants(Counter(company for company, _ in resolved.values()), cfg)  # "AWS" and "aws" become one company
    names = configured_names(cfg)
    page_names = {company_key(n): n for n in (rename.get(c, c) for c, _ in resolved.values()) if n != UNKNOWN}  # the names the page ends up listing

    def shown(company):
        """The name the page uses for a company in a person's history, whichever way the history spells it."""
        name = apply_alias(company, cfg)
        key = company_key(name)
        return page_names.get(key) or rename.get(names.get(key, name), names.get(key, name))
    for key, p in people.items():
        login = p["login"]
        profile = users.get(login or "", {})
        company, p["source"] = resolved[key]
        p["company"] = rename.get(company, company)
        contributors.append({
            "id": key, "login": login, "name": profile.get("name") or p["name"],
            "company": p["company"], "source": p["source"], "external": p["company"] not in internal and p["company"] != UNKNOWN,
            **{f: p[f] for f in FIELD.values()}, "merged_prs": p["merged_prs"],
            "contributions": sum(p[FIELD[k]] for k in counted),
            "repos": sorted(p["repos"]), "first": p["first"], "last": p["last"],
            # only the country goes into the data, never the text of the profile; None when it names none we know
            **({"country": places.country_of(profile.get("location"), locations)} if locations else {}),
            **({"history": [{"company": shown(x["company"]), "from": x["start"], "until": x["end"]} for x in p["history"]]} if p.get("history") else {}),
        })
        c = companies[p["company"]]
        for f in (*FIELD.values(), "merged_prs"):
            c[f] += p[f]
        c["contributions"] += contributors[-1]["contributions"]
        c["people"] += 1; c["repos"] |= p["repos"]

    monthly = defaultdict(lambda: defaultdict(lambda: {**{f: 0 for f in FIELD.values()}, "contributions": 0}))
    for key, kind, repo, ts, merged in events:
        m = monthly[people[key]["company"]][ts[:7]]
        m[FIELD[kind]] += 1
        m["contributions"] += kind in counted

    contributors.sort(key=lambda x: -x["contributions"])

    # Daily activity rows let the dashboard recompute everything for any date window:
    # [contributor index, repo index, "YYYY-MM-DD", commits, prs, issues, pr_comments, issue_comments]
    person_idx = {c["id"]: i for i, c in enumerate(contributors)}
    repo_idx = {r["name"]: i for i, r in enumerate(repos)}
    daily = defaultdict(lambda: [0] * len(KINDS))
    for key, kind, repo, ts, merged in events:
        daily[(person_idx[key], repo_idx[repo], ts[:10])][KINDS.index(kind)] += 1
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta_file = raw / "meta.json"
    window = json.loads(meta_file.read_text()) if meta_file.exists() else {}
    limit = window.pop("start", None)  # the optional top-level start in the config
    tracked = {r["name"] for r in repos}  # the state also keeps repos that were taken out of the config
    effective = [s["start"] for n, s in window.get("repo_state", {}).items() if n in tracked and s.get("start")]
    since = min(effective) if effective else limit  # the data begins where the earliest tracked repo does, whatever limit or own start put it there
    if since:
        window["since"] = since  # the page still reads the data start as `window.since`
    as_of = window.get("collected_at") or generated  # when the data was fetched; "last 24 hours" counts back from here
    merged_daily = defaultdict(int)
    for key, repo, ts in merged_prs:
        merged_daily[(person_idx[key], repo_idx[repo], ts[:10])] += 1
    prs = pr_timeline(pr_log, person_idx, repo_idx)
    activity = {"kinds": list(KINDS), "repos": [r["name"] for r in repos], "as_of": as_of,
                "rows": [[p, r, day, *n] for (p, r, day), n in sorted(daily.items(), key=lambda kv: kv[0][2])],
                "recent": recent_events(events, person_idx, repo_idx, as_of),
                # merged PRs: [contributor index, repo index, "YYYY-MM-DD", count], and the last 48 hours with the time
                "merged": [[p, r, day, n] for (p, r, day), n in sorted(merged_daily.items(), key=lambda kv: kv[0][2])],
                "merged_recent": recent_merged(merged_prs, person_idx, repo_idx, as_of)}

    company_rows = sorted(
        ({"company": k, "internal": k in internal, **{f: v[f] for f in FIELD.values()},
          "merged_prs": v["merged_prs"], "contributions": v["contributions"],
          "people": v["people"], "repos": len(v["repos"])}
         for k, v in companies.items()), key=lambda x: -x["contributions"])

    group_of = {full.lower(): name for name, members in groups or [] for full in members}
    repo_rows = []
    for r in repos:
        who = [c for c in contributors if r["name"] in c["repos"]]
        outside = [c for c in who if c["company"] not in internal]  # includes people with no identified company
        repo_rows.append({"name": r["name"], "stars": r["stargazers_count"], "url": r["html_url"],
                          "group": group_of.get((r.get("full_name") or "").lower(), "Ungrouped") if groups else None,
                          "start": window.get("repo_state", {}).get(r["name"], {}).get("start"),  # the day its collected history begins
                          "contributors": len(who),
                          "external_contributors": len(outside),
                          "external_companies": len({c["company"] for c in outside if c["company"] != UNKNOWN})})

    order = [name for name, _ in groups or []] + (["Ungrouped"] if groups else [])
    group_rows = [{"name": n, "repos": [r["name"] for r in repo_rows if r["group"] == n]} for n in order]
    group_rows = [g for g in group_rows if g["repos"]]  # a group none of whose repos has been collected is not shown

    known = [c for c in company_rows if c["company"] != UNKNOWN]
    attribution = defaultdict(int)
    for c in contributors:
        attribution[c["source"]] += 1
    skip = set(cfg["free_email_domains"])
    unmapped = defaultdict(int)  # candidate corporate domains to add to config/affiliations.yml
    for key, p in people.items():
        if p["company"] != UNKNOWN:
            continue
        for e in set(p["emails"]) | set(p["signoffs"]) | set(filter(None, [users.get(p["login"] or "", {}).get("email")])):
            dom = e.split("@")[-1]
            if dom not in skip and not company_of_domain(dom, cfg["email_domains"]) and not dom.endswith("noreply.github.com"):
                unmapped[dom] += 1
    return {"schema_version": SCHEMA_VERSION, "window": window, "activity": activity, "prs": prs, "generated": generated,
            "counted": list(counted), "exclude_self_comments": exclude_self_comments,
            "opted_out": len(opted),  # people who asked to be left out: nothing else about them is in this file
            # accounts left out of every number above, all-time: bots, service accounts, deleted accounts and unlinked commit authors
            "excluded": sorted(({"login": k, "kind": excluded_kind(k, cfg), **{f: v[f] for f in ("commits", "prs", "merged_prs", "issues", "comments")}, "is_login": v["is_login"], "repos": sorted(v["repos"])}
                                for k, v in excluded.items()), key=lambda e: -(e["prs"] + e["issues"] + e["comments"] + e["commits"])),
            "tiers": tiers or build_tiers(DEFAULT_TIERS),
            "totals": {"repos": len(repos), "contributors": len(contributors),
                       "external_contributors": sum(c["external"] for c in contributors),
                       "companies": len(known), "attribution": dict(attribution),
                       "coverage": round(1 - sum(c["company"] == UNKNOWN for c in contributors) / max(len(contributors), 1), 3),
                       "external_companies": len([c for c in known if not c["internal"]])},
            "companies": company_rows, "contributors": contributors, "repos": repo_rows, "groups": group_rows,
            "unmapped_domains": dict(sorted(unmapped.items(), key=lambda kv: (-kv[1], kv[0]))[:UNMAPPED_DOMAINS]),
            "monthly": {k: dict(sorted(v.items())) for k, v in monthly.items()}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--config", default="config/affiliations.yml")
    ap.add_argument("--metrics", default="config/metrics.yml")
    ap.add_argument("--out", default="site/data.json")
    ap.add_argument("--repos", default="config/repos.yml", help="where the repo groups are defined")
    ap.add_argument("--locations", default="config/locations.yml", help="how a profile's location text becomes a country")
    a = ap.parse_args(argv)
    counted, no_self = load_metrics(a.metrics)
    groups = load_groups(a.repos) if Path(a.repos).exists() else None
    locations = places.load_locations(a.locations) if Path(a.locations).exists() else None
    out = aggregate(a.raw, load_cfg(a.config), counted, no_self, load_tiers(a.metrics), groups, locations)
    Path(a.out).write_text(json.dumps(out))
    t = out["totals"]
    print(f"affiliation sources: {t['attribution']} (coverage {t['coverage']:.0%})")
    if out["unmapped_domains"]:
        print(f"unmapped email domains (add to config/affiliations.yml?), top 25 of {len(out['unmapped_domains'])}:", dict(list(out["unmapped_domains"].items())[:25]))
    print(f"{t['contributors']} contributors ({t['external_contributors']} external) from {t['companies']} companies across {t['repos']} repos")


if __name__ == "__main__":
    main()
