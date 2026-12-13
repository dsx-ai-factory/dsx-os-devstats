# Development

## GitHub token

Anonymous GitHub access is limited to 60 requests/hour, which is not enough for the full org. Use a token:

1. Create a **classic** personal access token at <https://github.com/settings/tokens> with **no scopes** ticked. Only
   public data is read, so no scope is needed, and `repo` must not be granted.
2. If the org enforces SAML SSO, click **Configure SSO** next to the token and authorize each org that owns a repo listed in `config/repos.yml` (for example `dsx-ai-factory` and `NVIDIA`).
3. Copy the template and add the token:
   ```bash
   cp .env.example .env     # .env is git-ignored; never commit it
   $EDITOR .env             # GITHUB_TOKEN=ghp_...
   ```

The tool loads `.env` automatically. A `GITHUB_TOKEN` already exported in your shell takes priority over `.env`, and CI
uses a repository secret instead (see [publishing](publishing.md)).

## Running

```bash
python3 devstats.py              # collect (skipped if under 24h old, otherwise only what changed) + aggregate + serve on :8000
python3 devstats.py --no-collect # reuse cached data/raw: fast loop when tuning config/affiliations.yml
node tools/pulse.js              # write site/pulse.json, pulse.md and pulse.svg from site/data.json (devstats.py does this before serving)
python3 devstats.py --collect-only # fetch into data/raw and stop (the slow, rate-limited step)
python3 devstats.py --force        # fetch everything in full, ignoring the cache rules
python3 devstats.py --no-serve   # collect + aggregate without serving
python3 devstats.py --repos nvkr community --max-pages 1   # quick smoke test; extra options go to the collector
python3 -m unittest discover -s tests
```

CI runs the two steps separately (`--collect-only`, then `--no-collect --no-serve`) and caches the GitHub profiles between
runs. The individual steps still work on their own: `collector/collect.py`, `collector/aggregate.py`, and serving `site/`.

The token is only needed for rate limits: the repos are public. Each contributor costs three extra API calls for profile, org
and event lookups; results are cached in `data/raw/users.json`, and `--skip-users` skips them. `--max-profiles N` caps
lookups per run (default 300). `--repos` takes names from `config/repos.yml`; an unknown name is an error.
Each repo is collected from its own beginning (its oldest commit, or the day it was created, whichever is earlier). `start:` in `config/repos.yml` is an optional limit on how far back to go (there is no command-line option); changing it makes the next run refetch the repos that use it in full (`--force` refetches every repo). A repo can have a `start` of its own (`- {repo: owner/name, start: 2019-02-26}`); changing that refetches only that repo, and changing the top-level date does not touch it.

Tests live in `tests/` and run against the fixtures in `tests/fixtures/raw/`.
