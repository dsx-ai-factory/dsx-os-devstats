# Development

```bash
export GITHUB_TOKEN=...        # recommended; anonymous access is limited to 60 requests/hour
python3 collector/collect.py   # add --repos nvkr community --max-pages 1 for a quick smoke test
python3 collector/aggregate.py
cd site && python3 -m http.server 8000   # open http://localhost:8000
python3 -m unittest discover -s tests    # run tests
```

`collect.py` only needs a token because of rate limits: the repos it reads are public. If the org enforces SAML SSO,
the token must be SSO-authorized for `dsx-ai-factory`. Each contributor costs three extra API calls for profile, org
and event lookups; results are cached in `data/raw/users.json`, and `--skip-users` skips them.

Tests live in `tests/` and run against the fixtures in `tests/fixtures/raw/`.
