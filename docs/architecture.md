# Architecture

Three steps, each reading the output of the one before. `python3 devstats.py` runs all of them.

```mermaid
flowchart LR
    R["config/repos.yml<br/>which repos"] --> C
    G[("GitHub REST API")] --> C["1. Collect<br/>collector/collect.py"]
    C --> RAW[("data/raw/*.json<br/>commits, PRs, issues,<br/>comments, profiles")]
    RAW --> A["2. Aggregate<br/>collector/aggregate.py"]
    AF["config/affiliations.yml<br/>config/metrics.yml<br/>who works where, what counts"] --> A
    A --> D[("site/data.json")]
    D --> S["3. Dashboard<br/>site/index.html"]
    S --> P["GitLab Pages<br/>(CI, daily)"]
```

| Step | Reads | Writes | Notes |
|---|---|---|---|
| Collect | `config/repos.yml`, GitHub API, `GITHUB_TOKEN` | `data/raw/` (git-ignored) | Slow and rate-limited. Comment text is never stored |
| Aggregate | `data/raw/`, `config/affiliations.yml`, `config/metrics.yml` | `site/data.json` | Takes seconds, so affiliation or metric changes re-run offline without re-fetching |
| Dashboard | `site/data.json` | nothing | Static page, no server logic. Recomputes every number in the browser for the selected date window |

Python 3.11+ with one dependency, PyYAML, for the config files. `data.json` carries daily activity rows (person, repo, day,
counts per type), which is what lets the page recompute for any date window.

## Which repos are tracked

`config/repos.yml` is the only source: one `owner/name` per line, and `#` comments a repo out. Nothing is discovered
from the GitHub org, so a new repo is not counted until it is added. It can include repos outside the org, such as
`NVIDIA/aicr`. The dashboard header links to it.

## What the dashboard shows

KPIs, repositories (contributors split into NVIDIA, other companies and no company identified), contributing companies
(click one to list its contributors), a company-by-month heatmap, monthly activity by contributor type, and a
filterable contributor table with the basis for each affiliation. Definitions are in [metrics](metrics.md) and how
companies are assigned is in [affiliation](affiliation.md).

"External" means a company not listed in `internal_companies`. People with no identified company are shown as
"External contributors (no company identified)", separate from named companies.
