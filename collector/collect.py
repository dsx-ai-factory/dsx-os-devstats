#!/usr/bin/env python3
"""Fetch commits, pull requests and user profiles for every public repo in a GitHub org.

Raw API data is written to data/raw/ so aggregation can be re-run offline.
Set GITHUB_TOKEN (SSO-authorized for the org) to avoid the 60 req/hour anonymous limit.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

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


def get(url, token):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "dsx-ai-factory-devstats"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
                return json.load(r), r.headers.get("Link", "")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and e.headers.get("X-RateLimit-Remaining") == "0":
                raise RateLimited(f"rate limit hit; resets at {e.headers.get('X-RateLimit-Reset')}")
            if e.code == 409:  # empty repository
                return [], ""
            if e.code >= 500 and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise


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


def slim_commit(c):
    commit = c["commit"]
    return {
        "sha": c["sha"],
        "login": (c.get("author") or {}).get("login"),
        "name": commit["author"].get("name"),
        "email": commit["author"].get("email"),
        "date": commit["author"].get("date"),
        "signoffs": signoff_emails(commit.get("message")),
    }


def fetch_user(login, token):
    """Profile company, public org memberships and emails the user commits with in other public repos."""
    u, _ = get(f"{API}/users/{login}", token)
    orgs, _ = get(f"{API}/users/{login}/orgs", token)
    events, _ = get(f"{API}/users/{login}/events/public?per_page=100", token)
    names = {n.lower() for n in (login, u.get("name")) if n}
    emails = set()
    for ev in events:
        if ev.get("type") != "PushEvent":
            continue
        for c in ev["payload"].get("commits", []):
            a = c.get("author") or {}
            if (a.get("name") or "").lower() in names and a.get("email"):
                emails.add(a["email"].lower())  # only commits this user authored, not ones they merely pushed
    return {"name": u.get("name"), "company": u.get("company"), "avatar_url": u.get("avatar_url"),
            "orgs": sorted(o["login"] for o in orgs), "event_emails": sorted(emails)}


def slim_pr(p):
    return {
        "number": p["number"],
        "login": (p.get("user") or {}).get("login"),
        "created_at": p["created_at"],
        "merged_at": p.get("merged_at"),
        "state": p["state"],
        "author_association": p.get("author_association"),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--org", default="dsx-ai-factory")
    ap.add_argument("--out", default="data/raw")
    ap.add_argument("--since", default="2025-01-01", help="ISO date; ignore older activity")
    ap.add_argument("--repos", nargs="*", help="limit to these repo names")
    ap.add_argument("--max-pages", type=int, help="cap pages per endpoint (smoke tests)")
    ap.add_argument("--skip-users", action="store_true", help="do not fetch profile company fields")
    args = ap.parse_args(argv)

    load_dotenv()
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("warning: no GITHUB_TOKEN (set it in .env, see .env.example); "
              "anonymous limit is 60 requests/hour", file=sys.stderr)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    since = args.since

    try:
        repos = [r for r in paginate(f"/orgs/{args.org}/repos", token, "&type=public")
                 if not args.repos or r["name"] in args.repos]
        (out / "repos.json").write_text(json.dumps(
            [{k: r[k] for k in ("name", "description", "stargazers_count", "forks_count", "archived", "pushed_at", "html_url")}
             for r in repos], indent=1))
        logins = set()
        for r in repos:
            name = r["name"]
            print(f"fetching {name}", file=sys.stderr)
            commits = [slim_commit(c) for c in paginate(
                f"/repos/{args.org}/{name}/commits", token, f"&since={since}T00:00:00Z", args.max_pages)]
            prs = [slim_pr(p) for p in paginate(
                f"/repos/{args.org}/{name}/pulls", token, "&state=all&sort=created&direction=desc",
                args.max_pages, stop=lambda p: p["created_at"][:10] < since)]
            (out / f"{name}.json").write_text(json.dumps({"commits": commits, "prs": prs}))
            logins |= {x["login"] for x in commits + prs if x["login"]}
        if not args.skip_users:
            users_file = out / "users.json"
            users = json.loads(users_file.read_text()) if users_file.exists() else {}
            for login in sorted(logins):
                if login.endswith("[bot]") or "orgs" in users.get(login, {}):
                    continue  # cached profiles from older runs lack orgs/event_emails and are refetched
                users[login] = fetch_user(login, token)
                users_file.write_text(json.dumps(users, indent=1))
    except RateLimited as e:
        print(f"error: {e}. Re-run later (cached users are kept) or set GITHUB_TOKEN.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
