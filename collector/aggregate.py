#!/usr/bin/env python3
"""Turn raw GitHub data (data/raw) into site/data.json with per-company and per-contributor stats."""
import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

UNKNOWN = "Unaffiliated / Unknown"


def load_cfg(path):
    cfg = json.loads(Path(path).read_text())
    cfg["company_aliases"] = {k.lower(): v for k, v in cfg["company_aliases"].items()}
    cfg["org_companies"] = {k.lower(): v for k, v in cfg.get("org_companies", {}).items()}
    cfg.setdefault("free_email_domains", [])
    return cfg


def is_bot(login, name, cfg):
    s = (login or name or "").lower()
    return s.endswith("[bot]") or s.removesuffix("[bot]") in cfg["bots"]


def _domain_company(emails, cfg):
    """Company for the most recently used email whose domain is mapped (people change employers)."""
    for e, _ in sorted(emails.items(), key=lambda kv: kv[1], reverse=True):
        company = cfg["email_domains"].get(e.split("@")[-1].lower())
        if company:
            return company
    return None


def resolve_company(login, p, profile, cfg):
    """Return (company, source). Sources, strongest first: manual, email, signoff, event_email, org, profile."""
    if login in cfg["login_overrides"]:
        return cfg["login_overrides"][login], "manual"
    company = _domain_company(p["emails"], cfg)
    if company:
        return company, "email"
    company = _domain_company(p["signoffs"], cfg)
    if company:
        return company, "signoff"
    company = _domain_company({e: "" for e in profile.get("event_emails", [])}, cfg)
    if company:
        return company, "event_email"
    for org in profile.get("orgs", []):
        company = cfg["org_companies"].get(org.lower())
        if company:
            return company, "org"
    c = (profile.get("company") or "").strip()
    if c:
        name = cfg["company_aliases"].get(c.lower(), c.lstrip("@").strip())
        if name:
            return name, "profile"
    return UNKNOWN, "unknown"


def aggregate(raw_dir, cfg):
    raw = Path(raw_dir)
    repos = json.loads((raw / "repos.json").read_text())
    users = json.loads((raw / "users.json").read_text()) if (raw / "users.json").exists() else {}

    people = defaultdict(lambda: {"commits": 0, "prs": 0, "merged_prs": 0, "repos": set(),
                                  "emails": {}, "signoffs": {}, "first": None, "last": None, "name": None, "login": None})
    events = []  # (person key, kind, repo, timestamp, merged)
    for r in repos:
        f = raw / f"{r['name']}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        for c in d["commits"]:
            if is_bot(c["login"], c["name"], cfg):
                continue
            key = c["login"] or c["email"] or c["name"]
            p = people[key]
            p["login"] = c["login"]
            p["name"] = p["name"] or c["name"]
            for bucket, em in (("emails", [c["email"]]), ("signoffs", c.get("signoffs", []))):
                for e in filter(None, em):
                    p[bucket][e.lower()] = max(p[bucket].get(e.lower(), ""), c["date"])
            events.append((key, "commit", r["name"], c["date"], False))
        for pr in d["prs"]:
            if not pr["login"] or is_bot(pr["login"], None, cfg):
                continue
            people[pr["login"]]["login"] = pr["login"]
            events.append((pr["login"], "pr", r["name"], pr["created_at"], bool(pr["merged_at"])))

    for key, kind, repo, ts, merged in events:
        p = people[key]
        p["repos"].add(repo)
        p["first"] = ts if p["first"] is None else min(p["first"], ts)
        p["last"] = ts if p["last"] is None else max(p["last"], ts)
        if kind == "commit":
            p["commits"] += 1
        else:
            p["prs"] += 1
            p["merged_prs"] += merged

    internal = set(cfg["internal_companies"])
    contributors = []
    companies = defaultdict(lambda: {"commits": 0, "prs": 0, "merged_prs": 0, "people": 0, "repos": set()})
    for key, p in people.items():
        login = p["login"]
        profile = users.get(login or "", {})
        p["company"], p["source"] = resolve_company(login, p, profile, cfg)
        contributors.append({
            "id": key, "login": login, "name": profile.get("name") or p["name"],
            "company": p["company"], "source": p["source"], "external": p["company"] not in internal and p["company"] != UNKNOWN,
            "commits": p["commits"], "prs": p["prs"], "merged_prs": p["merged_prs"],
            "repos": sorted(p["repos"]), "first": p["first"], "last": p["last"],
        })
        c = companies[p["company"]]
        c["commits"] += p["commits"]; c["prs"] += p["prs"]; c["merged_prs"] += p["merged_prs"]
        c["people"] += 1; c["repos"] |= p["repos"]

    monthly = defaultdict(lambda: defaultdict(lambda: {"commits": 0, "prs": 0}))
    for key, kind, repo, ts, merged in events:
        monthly[people[key]["company"]][ts[:7]]["commits" if kind == "commit" else "prs"] += 1

    contributors.sort(key=lambda x: -(x["commits"] + x["prs"]))
    company_rows = sorted(
        ({"company": k, "internal": k in internal, "commits": v["commits"], "prs": v["prs"],
          "merged_prs": v["merged_prs"], "people": v["people"], "repos": len(v["repos"])}
         for k, v in companies.items()), key=lambda x: -(x["commits"] + x["prs"]))

    repo_rows = []
    for r in repos:
        who = [c for c in contributors if r["name"] in c["repos"]]
        repo_rows.append({"name": r["name"], "stars": r["stargazers_count"], "url": r["html_url"],
                          "contributors": len(who),
                          "external_contributors": sum(c["external"] for c in who),
                          "companies": len({c["company"] for c in who if c["company"] != UNKNOWN})})

    known = [c for c in company_rows if c["company"] != UNKNOWN]
    attribution = defaultdict(int)
    for c in contributors:
        attribution[c["source"]] += 1
    skip = set(cfg["free_email_domains"]) | set(cfg["email_domains"])
    unmapped = defaultdict(int)  # candidate corporate domains to add to config/affiliations.json
    for key, p in people.items():
        if p["company"] != UNKNOWN:
            continue
        for e in set(p["emails"]) | set(p["signoffs"]):
            dom = e.split("@")[-1]
            if dom not in skip and not dom.endswith("noreply.github.com"):
                unmapped[dom] += 1
    return {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "totals": {"repos": len(repos), "contributors": len(contributors),
                       "external_contributors": sum(c["external"] for c in contributors),
                       "companies": len(known), "attribution": dict(attribution),
                       "coverage": round(1 - attribution.get("unknown", 0) / max(len(contributors), 1), 3),
                       "external_companies": len([c for c in known if not c["internal"]])},
            "companies": company_rows, "contributors": contributors, "repos": repo_rows,
            "unmapped_domains": dict(sorted(unmapped.items(), key=lambda kv: -kv[1])[:25]),
            "monthly": {k: dict(sorted(v.items())) for k, v in monthly.items()}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--config", default="config/affiliations.json")
    ap.add_argument("--out", default="site/data.json")
    a = ap.parse_args(argv)
    out = aggregate(a.raw, load_cfg(a.config))
    Path(a.out).write_text(json.dumps(out))
    t = out["totals"]
    print(f"affiliation sources: {t['attribution']} (coverage {t['coverage']:.0%})")
    if out["unmapped_domains"]:
        print("unmapped email domains (add to config/affiliations.json?):", out["unmapped_domains"])
    print(f"{t['contributors']} contributors ({t['external_contributors']} external) from {t['companies']} companies across {t['repos']} repos")


if __name__ == "__main__":
    main()
