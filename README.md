# DSX OS DevStats

[![Live dashboard](docs/live-dashboard.svg)](https://automatic-adventure-2my4nez.pages.github.io/)

A dashboard for the DSX OS open source repositories. It shows who contributes, which companies they work for, and how
healthy the community is, with NVIDIA shown separately from external companies so growth in outside contribution is
easy to see. It is rebuilt every night at midnight Pacific, and the top bar shows when the data was last collected.

## What the dashboard shows

Four sections. Pick the dates and the repositories (all, one, or a group) and every section follows. Most numbers are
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
- The dates, the repository or group, and the open Contributions and Health view are in the page address, so a link opens
  the same slice (a choice such as Table or Map, and the search boxes, are not). Clicking the title in the top bar resets
  everything.
- Bots and service accounts are left out and listed.
- A [summary card](https://automatic-adventure-2my4nez.pages.github.io/pulse.svg) of the last 30 days is published
  alongside, for slides and status updates.

## Keeping it accurate

- **Repositories** are listed in [config/repos.yml](config/repos.yml), with the groups they belong to.
- **Companies:** each person's company shows how it was decided (commit email, sign-off, org, GitHub profile, a hand-made
  entry and more; see [docs/affiliation.md](docs/affiliation.md)). Is one missing or wrong? Open an
  [Affiliation request](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/new?template=affiliation.yml); one person
  can list a whole team, and a workflow turns it into a pull request for a maintainer to review. Someone already attributed to
  another company is left as they are and flagged in a comment on the issue, for a maintainer to decide.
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

## Notices

NOTICE AND DISCLAIMER: This software automatically retrieves, accesses or interacts with external materials. Those retrieved materials are not distributed with this software and are governed solely by separate terms, conditions and licenses. You are solely responsible for finding, reviewing and complying with all applicable terms, conditions, and licenses, and for verifying the security, integrity and suitability of any retrieved materials for your specific use case. This software is provided "AS IS", without warranty of any kind. The author makes no representations or warranties regarding any retrieved materials, and assumes no liability for any losses, damages, liabilities or legal consequences from your use or inability to use this software or any retrieved materials. Use this software and the retrieved materials at your own risk.

The country outlines in `site/world.json` are derived from [Natural Earth](https://www.naturalearthdata.com/) data (public domain) through the [world-atlas](https://github.com/topojson/world-atlas) package, built by `tools/build_world.py`.

The world-atlas package is used under the ISC license:

Copyright 2013-2019 Michael Bostock

Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby granted, provided that the above copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

PyYAML is used under the MIT license.

Licensed under the Apache License 2.0; see [LICENSE](LICENSE).
