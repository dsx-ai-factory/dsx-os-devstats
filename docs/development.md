# Development

## GitHub token

Anonymous GitHub access is limited to 60 requests/hour, which is not enough for the full org. Use a token:

1. Create a **classic** personal access token at <https://github.com/settings/tokens> with **no scopes** ticked. Only
   public data is read, so no scope is needed, and `repo` must not be granted.
2. If the org enforces SAML SSO, click **Configure SSO** next to the token and authorize `dsx-ai-factory`.
3. Copy the template and add the token:
   ```bash
   cp .env.example .env     # .env is git-ignored; never commit it
   $EDITOR .env             # GITHUB_TOKEN=ghp_...
   ```

The tool loads `.env` automatically. A `GITHUB_TOKEN` already exported in your shell takes priority over `.env`, and CI
uses a masked CI/CD variable instead (see [publishing](publishing.md)).

## Running

```bash
python3 devstats.py              # collect + aggregate + serve on :8000
python3 devstats.py --no-collect # reuse cached data/raw: fast loop when tuning config/affiliations.json
python3 devstats.py --no-serve   # build site/data.json only (what CI runs)
python3 devstats.py --repos nvkr community --max-pages 1   # quick smoke test; extra options go to the collector
python3 -m unittest discover -s tests
```

The individual steps still work on their own: `collector/collect.py`, `collector/aggregate.py`, and serving `site/`.

The token is only needed for rate limits: the repos are public. Each contributor costs three extra API calls for profile, org
and event lookups; results are cached in `data/raw/users.json`, and `--skip-users` skips them.

Tests live in `tests/` and run against the fixtures in `tests/fixtures/raw/`.
