# Agent guidance

Rules for coding agents working in this repository. Detail lives in the docs.

## Read first

- [README.md](README.md): what this is
- [docs/architecture.md](docs/architecture.md): data flow and components
- [docs/development.md](docs/development.md): setup, running, tests
- [docs/metrics.md](docs/metrics.md): what counts as a contribution
- [docs/affiliation.md](docs/affiliation.md): how companies are assigned
- [CONTRIBUTING.md](CONTRIBUTING.md): how to make a change

## Layout

- `collector/collect.py`: fetches GitHub data into `data/raw/` (rate-limited, cached)
- `collector/aggregate.py`: turns raw data into `site/data.json`
- `site/`: static dashboard (`index.html`, shared calculations in `stats.js`)
- `tools/pulse.js`: builds the summary card (`pulse.json`, `pulse.svg`)
- `tools/check_affiliations.py`: checks the lines a pull request adds to `config/affiliations.yml` (a comment naming the person, the company's existing spelling); run by `.github/workflows/test.yml`
- `config/`: `repos.yml`, `affiliations.yml`, `metrics.yml`

## Rules

- **Change behavior with config first.** Repos, affiliations and counting rules
  are YAML in `config/`; edit those instead of adding code.
- **One calculation.** The dashboard and the summary card both use
  `site/stats.js`. Change numbers there, not in two places.
- **Keep the summary card in step with the dashboard.** If a change alters what Overview or Health show, update
  `tools/pulse.js`, its test and `docs/architecture.md` in the same change, or say in the pull request why not.
- **Standard library plus PyYAML only** for Python (3.11+). Do not add
  dependencies without asking.
- **Never read, print or commit `.env`, tokens or webhook URLs.** The GitHub
  token comes from the environment.
- **Ask before collecting data.** The collector spends the user's GitHub API
  quota. Do not run it, in full or in part, without being asked. Use
  `--no-collect` on cached data to rebuild the dashboard.
- **Generated files are not committed:** `data/raw/`, `site/data.json`,
  `site/pulse.json`, `site/pulse.svg`.
- **Name every manual affiliation** with a comment saying who the person is.
- **Every new `.py` or `.js` file starts with the SPDX header** (two lines, see CONTRIBUTING.md "License headers"),
  after a shebang if there is one. `tests/test_license_headers.py` fails without it.
- **A new third-party dependency or data file adds its license notice to `NOTICES`** in the same change.
- **Keep changes small.** Do not reformat or rename unrelated code.

## Verify

```bash
python3 -m unittest discover -s tests
node --test tests/stats.test.js
```

All tests must pass. If you change counting rules, update `docs/metrics.md`
and the tests in the same change.

## Changes

Fork, branch, sign off every commit (`git commit -s`), and open a pull
request. Do not merge it yourself. Run `git config core.hooksPath .githooks`
once per clone so a commit without a sign-off is rejected before it is pushed.

Do not push to `main`. A branch ruleset requires a pull request and the
`test` check, and rejects direct pushes.
