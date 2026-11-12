# DSX OS DevStats: who contributes to DSX OS, and from which companies

**[View the live dashboard →](https://miniature-adventure-vo6jjjn.pages.github.io/)** (refreshed nightly at midnight Pacific)

A [CNCF DevStats](https://devstats.cncf.io/)-style dashboard for the DSX OS open source repositories. It shows who
contributes (PRs, issues and comments) and which **companies** drive that activity, with NVIDIA shown separately from
external companies so growth in external contribution is easy to see.

The repos covered are exactly those listed in [config/repos.yml](config/repos.yml). They are not limited to one GitHub
org: any `owner/name` can be listed, and a repo is counted only once it is added there.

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
