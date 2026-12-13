# DSX OS DevStats

[![Live dashboard](docs/live-dashboard.svg)](https://automatic-adventure-2my4nez.pages.github.io/)

A dashboard for the DSX OS open source repositories. It shows who contributes, which companies they work for, and how
healthy the community is, with NVIDIA shown separately from external companies so growth in outside contribution is
easy to see. It is rebuilt every night at midnight Pacific, and the top bar shows when the data was last collected.
The same data is also published as plain text and JSON, with a field guide, so AI agents and scripts can read it ([how](docs/agents.md)).

## What the dashboard shows

Four sections. Pick the dates and the repositories (all, one, a group, or any few you tick) and every section follows. Most numbers are
split **NVIDIA / External / Unaffiliated**.

- **Overview:** headline numbers: contributions, merged PRs, contributors, new contributors, companies, and how quickly
  External PRs get a first reply.
- **Activity:** how contributions grow over time, and how many people are active each month, new or returning.
- **Health:**
  - how dependent the work is on a few people or companies: **bus factor**, **elephant factor**, concentration
  - **PR handling:** time to first reply and to merge, PRs with no reply, open PRs by age; click a number to list the PRs
- **Contributions:** the same people, four ways:
  - **by contributor:** tiers and a searchable table
  - **by company:** people and repositories per company, and a company-by-month heatmap
  - **by repository and group:** with bus and elephant factor for each
  - **by country:** a table or a world map

## Using the dashboard

- A "?" beside each section explains its terms.
- To look at a few repositories together, tick them in the Groups and Repositories tables, or type a name in **Add a
  repository or group**. **Copy link** in the selection bar shares exactly that selection
  (`?repos=a,b,c`; `?repo=name` and `?group=name` also work), and **Show all repositories** clears it.
- The dates, the repository or group, and the open Contributions and Health view are in the page address, so a link opens
  the same slice (a choice such as Table or Map, and the search boxes, are not). Clicking the title in the top bar resets
  everything.
- Bots and service accounts are left out and listed.
- A [summary card](https://automatic-adventure-2my4nez.pages.github.io/pulse.svg) of the last 30 days is published
  alongside, for slides and status updates.
- **For AI agents:** `llms.txt` lists every published file, `pulse.md` has the headline numbers as text, and
  [`docs/schema.md`](docs/schema.md) explains every field. [`docs/agents.md`](docs/agents.md) says what an agent can do with them.

## Keeping it accurate

- **Repositories** are listed in [config/repos.yml](config/repos.yml), with the groups they belong to.
- **Companies** are named only from evidence the person shows (a company email or GitHub org, the company on their profile) or declares in their own pull request. See [docs/affiliation.md](docs/affiliation.md). Anyone can also ask to be [left out entirely](docs/affiliation.md#leaving-the-dashboard).
- **What is counted** is defined in [docs/metrics.md](docs/metrics.md).

Inspired by [CNCF DevStats](https://devstats.cncf.io/).

## Contributing

Pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md), [GOVERNANCE.md](GOVERNANCE.md) and
[MAINTAINERS.md](MAINTAINERS.md). Report security issues as described in [SECURITY.md](SECURITY.md).

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env      # then put a no-scope GitHub token in .env (see docs/development.md)
python3 devstats.py       # collects, aggregates and serves http://localhost:8000
```

Requires Python 3.11+ and PyYAML (`requirements.txt`).

## Documentation

See [docs/](docs/README.md): [architecture](docs/architecture.md), [metrics](docs/metrics.md),
[company affiliation](docs/affiliation.md), [using it with AI agents](docs/agents.md), [data schema](docs/schema.md), [development](docs/development.md), [publishing](docs/publishing.md),
[roadmap](docs/roadmap.md).

## License and notices

Licensed under the Apache License 2.0; see [LICENSE](LICENSE). Third-party notices and the disclaimer about retrieved materials are in [NOTICES](NOTICES).
