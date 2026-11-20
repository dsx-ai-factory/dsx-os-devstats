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
- `tools/affiliation_request.py`: turns an Affiliation request issue into edits of `config/affiliations.yml` (run by `.github/workflows/affiliation.yml`)
- `config/`: `repos.yml`, `affiliations.yml`, `metrics.yml`

## Rules

- **Change behavior with config first.** Repos, affiliations and counting rules
  are YAML in `config/`; edit those instead of adding code.
- **One calculation.** The dashboard and the summary card both use
  `site/stats.js`. Change numbers there, not in two places.
- **Keep the summary card in step with the dashboard.** When a change alters what the Overview or Health sections show
  (a headline number, a label, a definition, the time wording), check `tools/pulse.js` and change it, its test and the Pulse
  part of `docs/architecture.md` in the same change. Regenerate the card locally with `node tools/pulse.js` to look at it;
  `pulse.json` and `pulse.svg` are generated files and are not committed. If the card should stay as it is, say why in the
  pull request.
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
request. Do not merge it yourself.

Do not push to `main`. A branch ruleset requires a pull request and the
`test` check, and rejects direct pushes.
