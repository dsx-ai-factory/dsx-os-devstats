# Contributing to DSX OS DevStats

Thanks for helping improve DSX OS DevStats. Most changes are small: a
repository to add, a company mapping to fix, or a tweak to the dashboard.

## Ways to contribute

1. **Report a bug, ask for a feature, or flag a wrong affiliation.** Open an
   [issue](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/new).
2. **Fix an affiliation.** Open an
   [Affiliation request](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/new?template=affiliation.yml)
   (a bot makes the pull request), or edit [`config/affiliations.yml`](config/affiliations.yml) yourself:
   add an email domain under `email_domains`, or a person under
   `login_overrides` with a comment naming them. See
   [docs/affiliation.md](docs/affiliation.md).
3. **Add or remove a repository.** Edit [`config/repos.yml`](config/repos.yml).
4. **Change how things are counted.** Edit
   [`config/metrics.yml`](config/metrics.yml) and read
   [docs/metrics.md](docs/metrics.md) first. This is a significant change; see
   [GOVERNANCE.md](GOVERNANCE.md).
5. **Fix a bug or improve the code, the dashboard or the docs.**

For anything bigger than a small fix, open an issue first so we agree on the
approach before you build it.

## Setting up

See [docs/development.md](docs/development.md) for the requirements, the GitHub
token, how to run the dashboard locally, and how to run the tests.

## Making a change

1. Fork the repository and create a branch in your fork.
2. Make your change and add or update a test if you changed behavior.
3. Run the tests (see [docs/development.md](docs/development.md)). All must pass.
4. Sign off every commit (`git commit -s`), which certifies the
   [Developer Certificate of Origin](https://developercertificate.org/). This
   applies to everyone, including NVIDIA employees.
5. Open a pull request that says what changed and why. If you changed how
   numbers are counted, include before and after numbers.

A maintainer reviews and merges it. The dashboard republishes automatically
every night.

### Fixing a missing sign-off

If the `DCO` check fails, add the sign-off to your commits and push again:

```bash
git commit --amend -s          # the last commit only
git rebase --signoff main      # every commit on your branch
git push --force-with-lease
```

Or, without rewriting your branch, add the remediation commit that the failing
check prints.

## Code of conduct and security

Everyone is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
Report security issues as described in [SECURITY.md](SECURITY.md), not in a
public issue or pull request.
