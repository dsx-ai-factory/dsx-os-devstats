# DSX OS DevStats

[![Live dashboard](docs/live-dashboard.svg)](https://automatic-adventure-2my4nez.pages.github.io/)

A dashboard for the DSX OS open source repositories. It shows who contributes, which companies they work for, and how
healthy the community is, with NVIDIA shown separately from external companies so growth in outside contribution is
easy to see.

- **How much is happening:** contributions over time, for any date range or repository.
- **Who contributes:** people, tiers and companies, split NVIDIA / external / unaffiliated.
- **How healthy it is:** how concentrated the work is across people and companies, and who is new or returning.
- **How we know:** every person's company shows how it was determined.

Rebuilt every night at midnight Pacific; the banner shows when the data was last collected. A
[summary card](https://automatic-adventure-2my4nez.pages.github.io/pulse.svg) of the last 30 days is published
alongside, for slides and status updates.

The repositories are listed in [config/repos.yml](config/repos.yml). A few large upstream projects (kubevirt,
kata-containers, ovn-kubernetes) are left out on purpose: their outside communities would swamp the picture.

Inspired by [CNCF DevStats](https://devstats.cncf.io/); affiliations also use [cncf/gitdm](https://github.com/cncf/gitdm).
What is counted is defined in [docs/metrics.md](docs/metrics.md).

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
