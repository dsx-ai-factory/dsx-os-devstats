# dsx-ai-factory-devstats

A [CNCF DevStats](https://devstats.cncf.io/)-style dashboard for [github.com/dsx-ai-factory](https://github.com/dsx-ai-factory):
who contributes across all public repos, and which **companies** drive that activity. NVIDIA is shown separately from
external companies so growth in external contribution is easy to see.

## Quick start

```bash
export GITHUB_TOKEN=...   # recommended; anonymous access is limited to 60 requests/hour
python3 collector/collect.py && python3 collector/aggregate.py
cd site && python3 -m http.server 8000   # open http://localhost:8000
```

Requires Python 3.11+ and nothing else.

## Documentation

See [docs/](docs/README.md): [architecture](docs/architecture.md), [company affiliation](docs/affiliation.md),
[development](docs/development.md), [publishing](docs/publishing.md), [roadmap](docs/roadmap.md).
