# dsx-ai-factory-devstats

A [CNCF DevStats](https://devstats.cncf.io/)-style dashboard for [github.com/dsx-ai-factory](https://github.com/dsx-ai-factory):
who contributes across all public repos, and which **companies** drive that activity. NVIDIA is shown separately from
external companies so growth in external contribution is easy to see.

## What it shows

- KPIs: repos, contributors, external contributors, external share, external companies
- Top companies by contributions (commits + PRs), colour-coded NVIDIA / external / unknown
- Monthly activity trend by company type
- Sortable, filterable contributor table (with an "External only" toggle)
- Per-repo contributor and company counts

## How it works

```
collector/collect.py    GitHub REST API -> data/raw/*.json  (commits, PRs, user profiles)
collector/aggregate.py  raw + config/affiliations.json -> site/data.json
site/index.html         static, dependency-free dashboard that reads data.json
```

Both scripts use only the Python standard library (3.11+).

### Company affiliation

Each contributor gets a company **and the signal that decided it** (shown as "Basis" in the dashboard, with an overall
"affiliation known" coverage figure). Signals, strongest first (see `config/affiliations.json`):

1. `manual`: `login_overrides`, a hand-curated fix for a specific GitHub login
2. `email`: author email domain (`email_domains`, e.g. `suse.com` -> SUSE); the most recent mapped email wins, so job changes are handled
3. `signoff`: domain of a `Signed-off-by:` (DCO) trailer, which is often corporate even when the author email is a `noreply` one
4. `event_email`: emails the user authored in their other public pushes (GitHub public events API, recent activity only)
5. `org`: public GitHub org membership (`org_companies`, e.g. `Rancher` -> SUSE)
6. `profile`: the free-text company field on their GitHub profile (`company_aliases` normalises variants like `@nvidia`)
7. otherwise `Unaffiliated / Unknown`, which is never counted as external

`Co-authored-by:` trailers are intentionally not used: they name other people, so they can't be tied to a login.
PR-only contributors have no commit email, so they can only be attributed by signals 4-6 or the manual mapping.

`aggregate.py` also prints `unmapped_domains`: non-free email domains seen on unaffiliated contributors. Review these
and add the ones you recognise to `email_domains`.

Bots (`dependabot`, `renovate`, `github-actions`, `[bot]` accounts) are excluded.

## Run locally

```bash
export GITHUB_TOKEN=...        # recommended; anonymous access is limited to 60 requests/hour
python3 collector/collect.py   # add --repos nvkr community --max-pages 1 for a quick smoke test
python3 collector/aggregate.py
cd site && python3 -m http.server 8000   # open http://localhost:8000
python3 -m unittest discover -s tests    # run tests
```

`collect.py` only needs a token because of rate limits: the repos it reads are public. If the org enforces SAML SSO,
the token must be SSO-authorized for `dsx-ai-factory`.

## Publishing

`.gitlab-ci.yml` runs the tests on every pipeline and, for scheduled or manual pipelines, refreshes the data and
publishes the site with GitLab Pages. Set a masked `GITHUB_TOKEN` CI/CD variable and add a pipeline schedule.

## Roadmap

- Issues, reviews and comments as contribution types (currently commits and PRs)
- `developers_affiliations`-style self-declared affiliations file and first-PR bot (step 2)
- Per-company and per-repo drill-down pages, time-range selector
- Incremental collection to keep runs fast and under rate limits
