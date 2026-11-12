# dsx-ai-factory-devstats

**[View the live dashboard →](https://miniature-adventure-vo6jjjn.pages.github.io/)** (refreshed nightly at midnight Pacific)

A [CNCF DevStats](https://devstats.cncf.io/)-style dashboard for [github.com/dsx-ai-factory](https://github.com/dsx-ai-factory):
who contributes across all public repos, and which **companies** drive that activity. NVIDIA is shown separately from
external companies so growth in external contribution is easy to see.

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env      # then put a no-scope GitHub token in .env (see docs/development.md)
python3 devstats.py       # collects, aggregates and serves http://localhost:8000
```

Requires Python 3.11+ and PyYAML (`requirements.txt`).

## Documentation

See [docs/](docs/README.md): [architecture](docs/architecture.md), [company affiliation](docs/affiliation.md),
[development](docs/development.md), [publishing](docs/publishing.md), [roadmap](docs/roadmap.md).
