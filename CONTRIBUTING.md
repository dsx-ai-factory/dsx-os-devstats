# Contributing to DSX OS DevStats

Thanks for helping improve DSX OS DevStats. Most changes are small: a
repository to add, a company mapping to fix, or a tweak to the dashboard.

## Ways to contribute

1. **Report a bug, ask for a feature, or flag a wrong affiliation.** Open an
   [issue](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/new).
2. **Fix an affiliation.** Edit [`config/affiliations.yml`](config/affiliations.yml) and open a pull request: add a person
   under `login_overrides` with a comment naming them, or an email domain under `email_domains`. GitHub's editor forks the
   repository and opens the pull request for you. See [docs/affiliation.md](docs/affiliation.md).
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

## License headers

Every new source file (`.py`, `.js`, `.sh`, or any script that starts with a shebang) starts with these two lines, in the file's own
comment syntax. A shebang stays on line 1 and the header follows it. Nothing else comes before it, not even a docstring or a blank line.

```python
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
```

```js
// SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0
```

`tests/test_license_headers.py` fails the `test` check when a source file (tracked, or new and not ignored) lacks them as its first two lines. Any year is accepted.

## Notices

A change that adds a third-party dependency or data file adds its license notice to [`NOTICES`](NOTICES) in the same pull request.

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

### Catching a missing sign-off before you push

The repository has a `commit-msg` hook that rejects a commit with no `Signed-off-by:` line. Turn it on once per clone:

```bash
git config core.hooksPath .githooks
```

It is a convenience, not the gate: it can be skipped or never installed, and the `DCO` check on the pull request still applies.

### Fixing a missing sign-off

If the `DCO` check fails, add the sign-off to your commits and push again:

```bash
git commit --amend -s          # the last commit only
git rebase --signoff main      # every commit on your branch
git push --force-with-lease
```

Or, without rewriting your branch, add the remediation commit that the failing
check prints.

## Signing Off Your Work

* We require that all contributors "sign-off" on their commits. This certifies that the contribution is your original work, or you have rights to submit it under the same license, or a compatible license.
* Any contribution which contains commits that are not Signed-Off will not be accepted.
* To sign off on a commit you simply use the `--signoff` (or `-s`) option when committing your changes:

  ```bash
  $ git commit -s -m "Add cool feature."
  ```

  This will append the following to your commit message:

  ```
  Signed-off-by: Your Name <your@email.com>
  ```

* Full text of the DCO (https://developercertificate.org/):

  ```
  Developer Certificate of Origin
  Version 1.1

  Copyright (C) 2004, 2006 The Linux Foundation and its contributors.

  Everyone is permitted to copy and distribute verbatim copies of this
  license document, but changing it is not allowed.


  Developer's Certificate of Origin 1.1

  By making a contribution to this project, I certify that:

  (a) The contribution was created in whole or in part by me and I
      have the right to submit it under the open source license
      indicated in the file; or

  (b) The contribution is based upon previous work that, to the best
      of my knowledge, is covered under an appropriate open source
      license and I have the right under that license to submit that
      work with modifications, whether created in whole or in part
      by me, under the same open source license (unless I am
      permitted to submit under a different license), as indicated
      in the file; or

  (c) The contribution was provided directly to me by some other
      person who certified (a), (b) or (c) and I have not modified
      it.

  (d) I understand and agree that this project and the contribution
      are public and that a record of the contribution (including all
      personal information I submit with it, including my sign-off) is
      maintained indefinitely and may be redistributed consistent with
      this project or the open source license(s) involved.
  ```

## Code of conduct and security

Everyone is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
Report security issues as described in [SECURITY.md](SECURITY.md), not in a
public issue or pull request.
