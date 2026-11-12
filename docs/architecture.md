# Architecture

```
collector/collect.py    GitHub REST API -> data/raw/*.json  (commits, PRs, issues, comments, user profiles)
collector/aggregate.py  raw + config/affiliations.json + config/metrics.json -> site/data.json
site/index.html         static, dependency-free dashboard that reads data.json
```

Both scripts use only the Python standard library (3.11+). `site/data.json` also carries daily activity rows (person, repo, day, counts per type), which is what lets the page
recompute everything for any date window without re-fetching. Raw API data is cached in `data/raw/` (git-ignored), so
aggregation and affiliation changes can be re-run offline without re-fetching.

## What the dashboard shows

In order: KPIs, repositories, external companies (click a company to list its contributors), a company-by-month
heatmap (NVIDIA hidden by default because it dominates the scale), monthly activity by contributor type, and a
sortable, filterable contributor table with the basis for each affiliation. Definitions are in [metrics](metrics.md).

"External" means a company not listed in `internal_companies`. People with no identified company are shown as
"External contributors (no company identified)", separate from confirmed external companies.

## Which repos are tracked

All public repos in the `dsx-ai-factory` GitHub org are collected automatically. Repos outside the org are listed in
`config/repos.json` under `extra_repos` (for example `NVIDIA/aicr`); the dashboard header links to that file.
