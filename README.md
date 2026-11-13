# DSX OS DevStats

[![Live dashboard](docs/live-dashboard.svg)](https://automatic-adventure-2my4nez.pages.github.io/)

Refreshed every night at midnight Pacific. A [summary card](https://automatic-adventure-2my4nez.pages.github.io/pulse.svg)
of the last 30 days is published alongside, for slides and status updates.

A [CNCF DevStats](https://devstats.cncf.io/)-style dashboard for the DSX OS open source repositories. It shows who
contributes (PRs, issues and comments) and which **companies** drive that activity, with NVIDIA shown separately from
external companies so growth in external contribution is easy to see.

All repositories that are part of DSX OS are included. The list is maintained in [config/repos.yml](config/repos.yml).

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
