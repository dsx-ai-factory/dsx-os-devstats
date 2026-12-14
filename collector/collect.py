#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Fetch commits, pull requests and user profiles for every public repo in a GitHub org.

Raw API data is written to data/raw/ so aggregation can be re-run offline.
Set GITHUB_TOKEN (SSO-authorized for the orgs that own the listed repos) to avoid the 60 req/hour anonymous limit.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

import repo_config

API = "https://api.github.com"


ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def load_dotenv(path=ENV_FILE):
    """Load KEY=VALUE lines from a git-ignored .env file; variables already in the environment win."""
    if not Path(path).is_file():
        return
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.removeprefix("export ").partition("=")
        value = value.strip().strip("\"'")
        if key.strip() and value:
            os.environ.setdefault(key.strip(), value)


class RateLimited(Exception):
    pass


def load_config(path=ENV_FILE.parent / "config" / "repos.yml"):
    try:
        return yaml.safe_load(path.read_text()) or {}
    except ValueError:  # YAML itself refuses a date such as 2025-13-40
        raise SystemExit(f"{path}: a date in it is not a real date")


def load_repos(path=ENV_FILE.parent / "config" / "repos.yml"):
    """The repos (`owner/name`) in config/repos.yml; it alone decides what is collected."""
    repos = [name for name, _ in repo_config.repo_entries(load_config(path), str(path))]
    if not repos:
        raise SystemExit(f"{path} lists no repos")
    return repos


def load_start(path=ENV_FILE.parent / "config" / "repos.yml"):
    """The optional `start:` date (YYYY-MM-DD) in config/repos.yml, a limit on how far back to collect for every repo that has no
    start of its own; None when it is not there, and then each repo is collected from its own beginning. A repository is fetched
    in full again when its start changes."""
    start = load_config(path).get("start")
    return None if start is None else repo_config.parse_date(start, f"{path}: `start:`")


EARLIEST = "2008-01-01"  # GitHub began in 2008, so an older commit date is a forged or broken one and says nothing about the repo


def repo_begins(full_name, created_at, token):
    """The day a repo's history begins (YYYY-MM-DD): its oldest commit, or the day it was created if that is earlier or it has no
    commits. A repo can hold commits older than its creation date (imported history). Two API calls."""
    day = created_at[:10]
    first, link = get(f"{API}/repos/{full_name}/commits?per_page=1", token)
    if not first:
        return day
    last = next((p.split(";")[0].strip(" <>") for p in link.split(",") if 'rel="last"' in p), None)
    oldest = get(last, token)[0][0] if last else first[0]  # the last page of one-commit pages is the oldest commit
    when = ((oldest.get("commit") or {}).get("author") or {}).get("date", "")[:10]
    return when if EARLIEST <= when < day else day


def load_repo_starts(path=ENV_FILE.parent / "config" / "repos.yml"):
    """{owner/name: start} for the repos that have a start of their own; the others use the top-level one."""
    return {name: start for name, start in repo_config.repo_entries(load_config(path), str(path)) if start}


ISO = "%Y-%m-%dT%H:%M:%SZ"


def fresh_cache(out, names, start, max_age_hours, now=None, repo_starts=None):
    """`collected_at` of the data in `out` if it can be reused as is, else None.

    Reusable means: a finished full run (not a smoke test), for the same repos and start dates, younger than `max_age_hours`."""
    try:
        meta = json.loads((Path(out) / "meta.json").read_text())
        age = (now or datetime.now(timezone.utc)) - datetime.strptime(meta["collected_at"], ISO).replace(tzinfo=timezone.utc)
    except (OSError, ValueError, KeyError):
        return None
    ok = (meta.get("complete") and not meta.get("max_pages") and not meta.get("skip_users")
          and sorted(meta.get("repos", [])) == sorted(names) and meta.get("start") == start and meta.get("repo_starts", {}) == (repo_starts or {})
          and age < timedelta(hours=max_age_hours)
          and all((Path(out) / f"{n.split('/')[1]}.json").exists() for n in names))
    return meta["collected_at"] if ok else None


OVERLAP = timedelta(hours=1)  # re-read a little before the last run so nothing is lost to clock skew or API lag
PROFILE_DAYS = 30             # a cached GitHub profile is refreshed after this long
UNPLACED_PROFILE_DAYS = 7     # ...or after this long when it names no company yet: a person may add one, or a public email
EMPTY = {"commits": [], "prs": [], "issues": [], "comments": []}


def parse_ts(ts):
    return datetime.strptime(ts, ISO).replace(tzinfo=timezone.utc)


def merge(old, new, key):
    """`old` items, with those in `new` replacing or extending them (matched on `key`)."""
    by = {key(x): x for x in old}
    by.update({key(x): x for x in new})
    return list(by.values())


def watermark(state, start, now, full_every_days):
    """ISO time to fetch changes from, or None when this repo needs a full fetch (never collected, other `start`, or a
    full refresh is due, which also picks up anything deleted on GitHub)."""
    try:
        if state["start"] != start or now - parse_ts(state["full_at"]) > timedelta(days=full_every_days):
            return None
        return (parse_ts(state["collected_at"]) - OVERLAP).strftime(ISO)
    except (KeyError, TypeError, ValueError):
        return None


def collect_repo(full_name, token, start, wm, old, max_pages=None):
    """Raw activity for one repo. With a watermark `wm` and the previous data `old`, only what changed since then is
    fetched and merged into `old`; otherwise everything from `start` on is fetched."""
    inc = wm is not None
    base = old if inc else EMPTY
    from_ts = wm if inc else f"{start}T00:00:00Z"
    path = f"/repos/{full_name}"
    commits = [slim_commit(c) for c in paginate(f"{path}/commits", token, f"&since={from_ts}", max_pages)]
    if inc:  # newest-updated first, so stop at the first PR not touched since the last run (also catches merges and closes)
        prs = [slim_pr(p) for p in paginate(f"{path}/pulls", token, "&state=all&sort=updated&direction=desc", max_pages,
                                            stop=lambda p: p["updated_at"] < wm)]
    else:
        prs = [slim_pr(p) for p in paginate(f"{path}/pulls", token, "&state=all&sort=created&direction=desc", max_pages,
                                            stop=lambda p: p["created_at"][:10] < start)]
    print(f"  {full_name}: {len(commits)} commits, {len(prs)} PRs{' changed' if inc else ''}; fetching issues and comments", file=sys.stderr)
    old_item = lambda x: x["created_at"][:10] < start  # noqa: E731  the feeds filter on update time, we count creation
    issues = [slim_issue(i) for i in paginate(
        f"{path}/issues", token, f"&state=all&sort=updated&direction=desc&since={from_ts}" if inc else "&state=all&sort=created&direction=desc",
        max_pages, stop=None if inc else old_item) if "pull_request" not in i]  # the issues feed also lists PRs
    comments = [c for c in (slim_comment(x) for x in
                list(paginate(f"{path}/issues/comments", token, f"&since={from_ts}", max_pages))
                + list(paginate(f"{path}/pulls/comments", token, f"&since={from_ts}", max_pages))) if not old_item(c)]
    changed = {p["number"] for p in prs}  # a PR that changed may have new commits
    prs = merge(base["prs"], prs, lambda p: p["number"])
    todo = [p for p in prs if not p["merged_at"] and p["login"] and ("pr_commits" not in p or p["number"] in changed)]  # also fills in PRs saved before this existed
    for p in todo:
        found = pr_commits(full_name, p, token, max_pages)
        if found is not None:
            p["pr_commits"] = found
    if todo:
        print(f"  {full_name}: read the commits of {len(todo)} unmerged PRs", file=sys.stderr)
    return {"commits": merge(base["commits"], commits, lambda c: c["sha"]),
            "prs": prs,
            "issues": merge(base["issues"], issues, lambda i: i["number"]),
            "comments": merge(base["comments"], comments, lambda c: c["url"] or c["id"])}  # ids of issue and review comments can collide


MAX_WAIT = 3900      # seconds a single rate-limit wait may last; the primary limit resets within an hour
MAX_WAITS = 12       # rate-limit waits allowed in one request before giving up


def wait_seconds(headers, now=None):
    """Seconds to wait before retrying a 403/429, or None if the response is not a rate limit."""
    retry = headers.get("Retry-After")  # secondary (abuse) limits
    if retry and retry.isdigit():
        return int(retry) + 1
    if headers.get("X-RateLimit-Remaining") == "0":
        reset = headers.get("X-RateLimit-Reset")
        return max(0, int(reset) - int(now or time.time())) + 5 if reset and reset.isdigit() else 60
    return None


SECONDARY_WAITS = 3   # waits of 60, 120 and 240 s for a secondary limit that names no reset time, then give up with RateLimited


def is_secondary_limit(e):
    """True for a 429, or a 403 whose message says rate limit or abuse: GitHub's secondary limits, which can come without
    Retry-After. Any other 403 (no access to the repository, say) is a permission error and must not be waited out."""
    if e.code == 429:
        return True
    try:
        message = json.loads(e.read() or b"{}").get("message", "").lower()
    except (AttributeError, OSError, ValueError, TypeError):
        return False
    return "rate limit" in message or "abuse" in message


def get(url, token, retries=4):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "dsx-os-devstats"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    attempt = waits = secondary = 0
    while True:
        last = attempt == retries - 1
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
                return json.load(r), r.headers.get("Link", "")
        except urllib.error.HTTPError as e:
            wait = wait_seconds(e.headers) if e.code in (403, 429) else None
            if wait is None and e.code in (403, 429) and is_secondary_limit(e):
                secondary += 1
                if secondary > SECONDARY_WAITS:
                    raise RateLimited("secondary rate limit; still limited after waiting")
                wait = 60 * 2 ** (secondary - 1)
            if wait is not None:
                waits += 1
                if wait > MAX_WAIT or waits > MAX_WAITS:
                    raise RateLimited(f"rate limit hit; resets in {wait}s")
                print(f"  rate limit hit: waiting {wait}s", file=sys.stderr)
                time.sleep(wait)
                continue  # waiting does not use up a retry
            if e.code == 409:  # empty repository
                return [], ""
            if e.code < 500 or last:
                raise
        except (TimeoutError, urllib.error.URLError, ConnectionError) as e:  # slow or flaky network: retry
            if last:
                raise
            print(f"  retrying after {type(e).__name__}: {url}", file=sys.stderr)
        time.sleep(2 ** attempt)
        attempt += 1


def paginate(path, token, params="", max_pages=None, stop=None):
    """Yield items across pages; `stop(item)` returning True ends pagination early."""
    url = f"{API}{path}?per_page=100{params}"
    pages = 0
    while url:
        items, link = get(url, token)
        for item in items:
            if stop and stop(item):
                return
            yield item
        pages += 1
        if max_pages and pages >= max_pages:
            return
        url = next((p.split(";")[0].strip(" <>") for p in link.split(",") if 'rel="next"' in p), None)


SIGNOFF_RE = re.compile(r"^Signed-off-by:\s*.*?<([^<>\s]+@[^<>\s]+)>\s*$", re.IGNORECASE | re.MULTILINE)


def signoff_emails(message):
    """Emails from `Signed-off-by:` trailers (DCO). Often a corporate address even when the author email is private.

    `Co-authored-by:` is deliberately ignored: it names other people, so it cannot be tied to this commit's login.
    """
    return sorted({m.lower() for m in SIGNOFF_RE.findall(message or "")})


PR_REF = re.compile(r"\(#\d+\)\s*$|^Merge pull request #\d+")  # a squash commit ("Title (#123)") or a PR merge commit


def slim_commit(c):
    """`pr` is True for a commit that is the same work as a PR (the squash or merge commit GitHub writes for it), and
    `merge` for any merge commit; the aggregator counts only the other, direct, commits as contributions."""
    commit = c["commit"]
    subject = (commit.get("message") or "").split("\n", 1)[0].strip()
    return {
        "sha": c["sha"],
        "login": (c.get("author") or {}).get("login"),
        "name": commit["author"].get("name"),
        "email": commit["author"].get("email"),
        "date": commit["author"].get("date"),
        "signoffs": signoff_emails(commit.get("message")),
        "pr": bool(PR_REF.search(subject)),
        "merge": len(c.get("parents") or []) > 1,
    }


def slim_pr_commit(c):
    """What a commit inside a PR tells about who wrote it: the author's login, name and email and the DCO sign-off emails."""
    commit = c["commit"]
    return {"login": (c.get("author") or {}).get("login"), "name": commit["author"].get("name"), "email": commit["author"].get("email"),
            "date": commit["author"].get("date"), "signoffs": signoff_emails(commit.get("message"))}


def pr_commits(full_name, pr, token, max_pages=None):
    """The PR author's own commits in an unmerged PR, as affiliation signals. A merged PR leaves its commits on the default
    branch, where they are read anyway; an open or closed one keeps them on its branch only. Not counted as contributions.
    Commits by other people on the branch are dropped: their email or sign-off says nothing about the PR's author."""
    try:
        found = [slim_pr_commit(c) for c in paginate(f"/repos/{full_name}/pulls/{pr['number']}/commits", token,
                                                     max_pages=min(3, max_pages) if max_pages else 3)]  # the API lists at most 250 (3 pages); --max-pages caps it further
    except urllib.error.HTTPError as e:  # a rate limit is not one of these: get() waits it out or raises RateLimited, which passes through here
        print(f"  {full_name}#{pr['number']}: commits not readable ({e.code}); will try again next run", file=sys.stderr)
        return None
    except (TimeoutError, urllib.error.URLError, ConnectionError) as e:  # get() has used up its retries: skip this PR, do not lose the whole repo
        print(f"  {full_name}#{pr['number']}: commits not readable ({type(e).__name__}); will try again next run", file=sys.stderr)
        return None
    return [c for c in found if c["login"] and c["login"] == pr["login"]]


def fetch_user(login, token):
    """Profile company, public email, location and public org memberships: what the person shows on their own GitHub profile."""
    try:
        u, _ = get(f"{API}/users/{login}", token)
        orgs, _ = get(f"{API}/users/{login}/orgs", token)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        print(f"  no profile for {login} (deleted account?)", file=sys.stderr)
        return {"name": None, "company": None, "email": None, "avatar_url": None, "location": None, "orgs": []}
    return {"name": u.get("name"), "company": u.get("company"), "email": (u.get("email") or "").lower() or None, "avatar_url": u.get("avatar_url"),
            "location": u.get("location") or None, "orgs": sorted(o["login"] for o in orgs)}


def drop_event_emails(users_file):
    """Emails from pushes in other repositories were once cached with each profile. No signal reads them, so remove them
    from a cache saved by an older run. Rewrites the file only when it held any."""
    if not users_file.exists():
        return
    users = json.loads(users_file.read_text())
    if any("event_emails" in u for u in users.values()):
        for u in users.values():
            u.pop("event_emails", None)
        users_file.write_text(json.dumps(users, indent=1))


def fetch_location(login, token):
    """The free-text location of a profile (None when empty or the account is gone): one call, for profiles saved before it was kept."""
    try:
        u, _ = get(f"{API}/users/{login}", token)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        return None
    return u.get("location") or None


def locations_to_fetch(users, counts, limit):
    """Logins whose saved profile has no `location` yet, most active first, at most `limit` of them; also the number left for a later run.
    Meant to run after the full lookups, which bring the location with them."""
    todo = sorted((l for l in counts if not l.endswith("[bot]") and "orgs" in users.get(l, {}) and "location" not in users[l]), key=lambda l: (-counts[l], l))
    return todo[:limit], max(0, len(todo) - limit)


def profiles_to_fetch(users, counts, now, limit):
    """Logins whose profile is missing or older than PROFILE_DAYS, most active first and missing before stale, at most
    `limit` of them; also the number left for a later run. Entries from older runs are stamped, not refetched."""
    missing, stale = [], []
    for login in counts:
        u = users.get(login)
        if login.endswith("[bot]"):
            continue
        if u and "orgs" in u:  # entries from older runs lack orgs and are refetched
            u.setdefault("fetched_at", now.strftime(ISO))  # stamp old entries rather than refetching them all at once
            age = now - parse_ts(u["fetched_at"])
            if "email" not in u:  # saved before the public email was kept: look it up once, whatever the age or company
                due = True
            elif u.get("company"):
                due = age >= timedelta(days=PROFILE_DAYS)
            else:  # nothing to place this person by yet: look again sooner, a person may add a company or a public email
                due = age >= timedelta(days=UNPLACED_PROFILE_DAYS)
            if not due:
                continue
            stale.append(login)
        else:
            missing.append(login)
    by_activity = lambda l: (-counts[l], l)  # noqa: E731
    todo = sorted(missing, key=by_activity) + sorted(stale, key=by_activity)
    return todo[:limit], max(0, len(todo) - limit)


def slim_pr(p):
    return {
        "number": p["number"],
        "title": p.get("title"),
        "url": p.get("html_url"),
        "login": (p.get("user") or {}).get("login"),
        "created_at": p["created_at"],
        "merged_at": p.get("merged_at"),
        "merge_commit_sha": p.get("merge_commit_sha"),  # the commit a merged PR produced; it is the PR's work, not a direct commit
        "state": p["state"],
        "author_association": p.get("author_association"),
    }


def slim_issue(i):
    return {
        "number": i["number"],
        "title": i.get("title"),
        "url": i.get("html_url"),
        "login": (i.get("user") or {}).get("login"),
        "created_at": i["created_at"],
        "state": i["state"],
    }


def slim_comment(c):
    """A comment on an issue or PR. `target` comes from the URL because the repo-wide comment feeds mix both.

    The body is deliberately not stored: only who commented, where and when.
    """
    url = c.get("html_url") or ""
    number = (c.get("issue_url") or c.get("pull_request_url") or "").rstrip("/").rsplit("/", 1)[-1]
    return {
        "id": c["id"],
        "login": (c.get("user") or {}).get("login"),
        "created_at": c["created_at"],
        "number": int(number) if number.isdigit() else None,
        "target": "pr" if "/pull/" in url else "issue",
        "url": url,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="data/raw")
    ap.add_argument("--repos", nargs="*", help="limit to these repo names")
    ap.add_argument("--max-pages", type=int, help="cap pages per endpoint (smoke tests)")
    ap.add_argument("--skip-users", action="store_true", help="do not fetch profile company fields")
    ap.add_argument("--force", action="store_true", help="refetch everything, ignoring recent data and per-repo watermarks")
    ap.add_argument("--full-every-days", type=float, default=7, help="refetch a repo in full this often (default 7); in between only changes are fetched")
    ap.add_argument("--max-age-hours", type=float, default=24, help="reuse data/raw if it is younger than this (default 24)")
    ap.add_argument("--max-profiles", type=int, default=300, help="look up at most this many contributor profiles per run, most active first (default 300; the rest wait for the next run)")
    ap.add_argument("--max-wait-minutes", type=float, default=65, help="wait this long at most for a rate limit to reset before stopping (default 65)")
    args = ap.parse_args(argv)

    load_dotenv()
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("warning: no GITHUB_TOKEN (set it in .env, see .env.example); "
              "anonymous limit is 60 requests/hour", file=sys.stderr)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    drop_event_emails(out / "users.json")  # before anything can return early, and whether or not profiles are fetched
    start = load_start()
    own_starts = load_repo_starts()  # repos collected from a date of their own

    all_names = load_repos()
    names = [full for full in all_names if not args.repos or full.split("/")[1] in args.repos]
    unknown = sorted(set(args.repos or []) - {full.split("/")[1] for full in all_names})
    if unknown:
        raise SystemExit(f"error: not in config/repos.yml: {', '.join(unknown)}")
    global MAX_WAIT
    MAX_WAIT = int(args.max_wait_minutes * 60)
    repo_starts = {n: own_starts[n] for n in names if n in own_starts}
    cached = None if args.force else fresh_cache(out, names, start, args.max_age_hours, repo_starts=repo_starts)
    if cached:
        print(f"using data collected at {cached} (under {args.max_age_hours:g}h old, same repos); use --force to refetch")
        return 0

    try:
        repos = [get(f"{API}/repos/{full}", token)[0] for full in names]
        (out / "repos.json").write_text(json.dumps(
            [{k: r[k] for k in ("name", "full_name", "description", "stargazers_count", "forks_count", "archived", "pushed_at", "html_url")}
             for r in repos], indent=1))
        started = time.strftime(ISO, time.gmtime())
        try:
            old_meta = json.loads((out / "meta.json").read_text())
        except (OSError, ValueError):
            old_meta = {}
        state = old_meta.get("repo_state", {})
        meta = {"start": start, "repo_starts": repo_starts, "collected_at": started, "repos": names, "repo_state": state,
                "max_pages": args.max_pages, "skip_users": args.skip_users, "complete": False}
        (out / "meta.json").write_text(json.dumps(meta))  # marked complete only after everything below succeeded
        counts = Counter()
        for configured, r in zip(names, repos):  # each configured name with its API response; a renamed repo answers under its new name
            name = r["name"]
            if configured in repo_starts:
                from_day = repo_starts[configured]  # this repo's own start
            elif start:
                from_day = start  # the top-level limit
            else:  # no start at all: from the repo's own beginning, worked out once and kept in its state
                from_day = (state.get(name) or {}).get("begins") or repo_begins(r["full_name"], r["created_at"], token)
            repo_started = time.strftime(ISO, time.gmtime())
            wm = None if args.force or args.max_pages else watermark(state.get(name), from_day, datetime.now(timezone.utc), args.full_every_days)
            old = None
            if wm:
                try:
                    old = json.loads((out / f"{name}.json").read_text())
                except (OSError, ValueError):
                    wm = None  # the raw file is gone: start over
            print(f"fetching {name}" + (f" (changes since {wm})" if wm else " (everything)"), file=sys.stderr)
            data = collect_repo(r["full_name"], token, from_day, wm, old, args.max_pages)
            (out / f"{name}.json").write_text(json.dumps(data))
            if args.max_pages:
                state.pop(name, None)  # a capped smoke test must not look like a finished collection
            else:
                state[name] = {"start": from_day, **({"begins": from_day} if configured not in repo_starts and not start else {}), "collected_at": repo_started,
                               "full_at": state[name]["full_at"] if wm else repo_started}
            (out / "meta.json").write_text(json.dumps(meta))  # a run that stops part-way keeps the repos it finished
            counts.update(x["login"] for x in sum(data.values(), []) if x["login"])
        if not args.skip_users:
            users_file = out / "users.json"
            users = json.loads(users_file.read_text()) if users_file.exists() else {}
            now = datetime.now(timezone.utc)
            todo, deferred = profiles_to_fetch(users, counts, now, args.max_profiles)
            if deferred:
                print(f"looking up {len(todo)} profiles; {deferred} more wait for the next run (--max-profiles {args.max_profiles})", file=sys.stderr)
            for login in todo:
                users[login] = {**fetch_user(login, token), "fetched_at": now.strftime(ISO)}
                users_file.write_text(json.dumps(users, indent=1))
            todo, deferred = locations_to_fetch(users, counts, args.max_profiles)
            if deferred:
                print(f"looking up {len(todo)} locations; {deferred} more wait for the next run (--max-profiles {args.max_profiles})", file=sys.stderr)
            for login in todo:
                users[login]["location"] = fetch_location(login, token)
                users_file.write_text(json.dumps(users, indent=1))
            users_file.write_text(json.dumps(users, indent=1))
        (out / "meta.json").write_text(json.dumps({**meta, "complete": True}))
    except RateLimited as e:
        print(f"error: {e}. Re-run later (finished repos and cached users are kept) or set GITHUB_TOKEN.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
