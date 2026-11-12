# Development

```bash
export GITHUB_TOKEN=...          # recommended; anonymous access is limited to 60 requests/hour
python3 devstats.py              # collect + aggregate + serve on :8000
python3 devstats.py --no-collect # reuse cached data/raw: fast loop when tuning config/affiliations.json
python3 devstats.py --no-serve   # build site/data.json only (what CI runs)
python3 devstats.py --repos nvkr community --max-pages 1   # quick smoke test; extra options go to the collector
python3 -m unittest discover -s tests
```

The individual steps still work on their own: `collector/collect.py`, `collector/aggregate.py`, and serving `site/`.

`collect.py` only needs a token because of rate limits: the repos it reads are public. If the org enforces SAML SSO,
the token must be SSO-authorized for `dsx-ai-factory`. Each contributor costs three extra API calls for profile, org
and event lookups; results are cached in `data/raw/users.json`, and `--skip-users` skips them.

Tests live in `tests/` and run against the fixtures in `tests/fixtures/raw/`.
