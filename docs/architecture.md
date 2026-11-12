# Architecture

```
collector/collect.py    GitHub REST API -> data/raw/*.json  (commits, PRs, user profiles)
collector/aggregate.py  raw + config/affiliations.json -> site/data.json
site/index.html         static, dependency-free dashboard that reads data.json
```

Both scripts use only the Python standard library (3.11+). Raw API data is cached in `data/raw/` (git-ignored), so
aggregation and affiliation changes can be re-run offline without re-fetching.

## What the dashboard shows

- KPIs: repos, contributors, external contributors, external share, external companies, affiliation coverage
- Top companies by contributions (commits + PRs), colour-coded NVIDIA / external / unknown
- Monthly activity trend by company type
- Sortable, filterable contributor table with an "External only" toggle and the basis for each affiliation
- Per-repo contributor and company counts

"External" means a known company that is not listed in `internal_companies`. Unaffiliated / unknown contributors are
never counted as external.
