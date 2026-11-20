# DSX OS DevStats

[![Live dashboard](docs/live-dashboard.svg)](https://automatic-adventure-2my4nez.pages.github.io/)

A dashboard for the DSX OS open source repositories. It shows who contributes, which companies they work for, and how
healthy the community is, with NVIDIA shown separately from external companies so growth in outside contribution is
easy to see.

## What the dashboard shows

Four sections, for any date range (including the last 24 hours) and for all repositories, one repository or one group of
them. Most numbers are split **NVIDIA / External / Unaffiliated**.

- **Overview:** the dates and repositories the page follows, and the headline numbers: contributions, merged PRs,
  contributors, new contributors, contributing companies, and how quickly External PRs get a first reply.
- **Activity:** contributions over time (running total or per month, by kind of contribution) and active contributors per
  month, new against returning, with retention.
- **Health:** how dependent the work is on a few people or companies (**bus factor**, **elephant factor**, how
  concentrated the work is) and who is joining. **PR handling** shows time to first reply and to merge, PRs closed or still
  open with no reply, and open PRs by age, by who opened them; click any number to list the PRs behind it.
- **Contributions:** the same people read four ways: **by contributor** (tiers and a searchable table), **by company**
  (with each company's people and repositories, and a company-by-month heatmap), **by repository and group** (with bus and
  elephant factor for each) and **by country** (table or world map).

Every person's company comes with how it was decided (commit email, sign-off, org, GitHub profile, a hand-made entry and
more; see [docs/affiliation.md](docs/affiliation.md)). A "?" beside each section explains its terms, the dates, repository,
group and view are kept in the page address so a link opens the same slice, and clicking the title in the top bar resets it.
Bots and service accounts are left out and listed.

Rebuilt every night at midnight Pacific; the top bar shows when the data was last collected. A
[summary card](https://automatic-adventure-2my4nez.pages.github.io/pulse.svg) of the last 30 days is published
alongside, for slides and status updates.

## Keeping it accurate

- **Repositories** are listed in [config/repos.yml](config/repos.yml), with the groups they belong to.
- **Companies:** is a company missing or wrong? Open an
  [Affiliation request](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/new?template=affiliation.yml); one person
  can list a whole team, and a workflow turns it into a pull request for a maintainer to review.
- **What is counted** is defined in [docs/metrics.md](docs/metrics.md).

Inspired by [CNCF DevStats](https://devstats.cncf.io/); affiliations also use [cncf/gitdm](https://github.com/cncf/gitdm).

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
