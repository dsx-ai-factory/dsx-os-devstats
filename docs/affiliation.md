# Company affiliation

Each contributor gets a company **and the signal that decided it** (shown as "Basis" in the dashboard, with an overall
"affiliation known" coverage figure). Signals, strongest first (configured in `config/affiliations.yml`):

1. `manual`: `login_overrides`, a hand-curated fix for a specific GitHub login
2. `dated`: an entry under `dated_affiliations` in `config/affiliations.yml` ([employers over time](#employers-over-time)); today's employer is used
3. `email`: author email domain (`email_domains`, e.g. `suse.com` -> SUSE); the most recent mapped email wins, so job changes are handled; a host under a mapped domain counts as that domain (`a.colossus.nvidia.com` is NVIDIA) and an exact entry beats its parent
4. `signoff`: domain of a `Signed-off-by:` (DCO) trailer, which is often corporate even when the author email is a `noreply` one
5. `event_email`: emails the user authored in their other public pushes (GitHub public events API, recent activity only)
6. `profile_email`: the public email shown on their GitHub profile, if its domain is in `email_domains`
7. `org`: public GitHub org membership (`org_companies`, e.g. `Rancher` -> SUSE)
8. `profile`: the free-text company field on their GitHub profile, cleaned up as described under [Company names](#company-names)
9. otherwise `Unaffiliated / Unknown`

`Co-authored-by:` trailers are intentionally not used: they name other people, so they can't be tied to a login.
PR-only contributors have no commit email, so they can only be attributed by signals 5-8 or the manual mapping.

Bots, service accounts and deleted accounts are excluded and listed on the dashboard (see [metrics](metrics.md#not-counted)).

## Company names

Profile text is free text, so it is cleaned up before it becomes a company:

- **Not an employer:** text matching `non_companies` ("Unemployed", "Independent Consultant", "Available for Hire", "Formerly @x") is ignored, so the person is Unaffiliated unless another signal names a company. The list is regular expressions, case-insensitive.
- **Known brands:** `company_aliases` maps a spelling to the name to show (`aws` and `Aws` become `AWS`, `vmware` becomes `VMware`).
- **Other variants:** spellings that differ only by case, punctuation or a legal form (`Inc`, `Ltd`, `Limited`, `Corp`, `GmbH` and similar) are merged into one company. The name shown is the one the config uses, else the most common spelling.

This applies to every signal's company name, not only the profile, so "Red Hat" from an email domain and "Red Hat Inc." from a profile are one company. Brand differences that go beyond that, such as `Lambda.ai` and `Lambda` or `Mistral` and `Mistral AI`, need an entry in `company_aliases`.

A profile company is still the person's own words. Most external companies on the dashboard have a single contributor and a company taken from a profile, so treat the company count as an upper bound.

## Declaring affiliations

Anyone can say which company they, or people at their company, work for. The simplest way is a **pull request that adds
one line**:

1. Open [`config/affiliations.yml`](https://github.com/dsx-ai-factory/dsx-os-devstats/edit/main/config/affiliations.yml) in
   GitHub's editor. If you cannot push to the repository, GitHub forks it and opens the pull request for you.
2. Under `login_overrides`, add the person, with a comment naming them (every manual affiliation has one):
   ```yaml
     octocat: NVIDIA  # Mona Lisa Octocat
   ```
   Use the company's spelling already in the file (`Fireworks AI`, not `Fireworks AI Inc.`). To map everyone who commits
   with a work email domain, add it under `email_domains` instead (`example.com: Example Corp`).
3. Say in the pull request that you are that person, or are authorised to speak for them: the company next to each login
   appears on the dashboard, and the pull request is public. The [affiliation pull request
   template](https://github.com/dsx-ai-factory/dsx-os-devstats/compare?template=affiliation.md) has this wording.
4. Every commit needs a sign-off (see [CONTRIBUTING.md](../CONTRIBUTING.md)). If the `DCO` check fails on a commit made in
   the browser, follow the instructions the check prints.

If you would rather not touch the repository, open an
[Affiliation request](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/new?template=affiliation.yml) issue with the
company, a list of GitHub logins and, optionally, the company's email domains. One person can list a whole team.

The workflow `.github/workflows/affiliation.yml` runs `tools/affiliation_request.py` on the new issue. It checks that each
login exists, writes a `login_overrides` line (named with the person's GitHub name, or "no public name on GitHub", and the issue
number) and an `email_domains` line for each new domain, and opens a pull request that a maintainer reviews like any other
change. The company is written with the spelling the config already uses (`Fireworks AI Inc.` joins `Fireworks AI`).
It leaves alone, and lists for the maintainer, anyone already attributed to another company, a login that does not exist,
and personal mail domains. A request with nothing to change gets a comment and no pull request.

The issue text is untrusted, so the script never runs it: logins and domains must match a strict pattern, a company name that
is not plain text is written as a quoted string, and a request is limited to 300 logins.

## Improving accuracy

`data.json` lists `unmapped_domains`: the 200 most common non-free email domains seen on unaffiliated contributors (the
log shows the top 25). Review them and add the ones you recognise to `email_domains`; a university's domain maps to the
university. Use `login_overrides` for individuals the signals miss. Changes to the
config are made via MR.

## Employers over time

`dated_affiliations` in `config/affiliations.yml` lists people with their employers and dates:

```yaml
dated_affiliations:
  alice:
    emails: [alice@old.com, alice@new.com]
    employers:
      - {company: Intel, until: 2023-03-01}
      - {company: NVIDIA, from: 2023-03-01}
```

- One entry per person. The GitHub login (the key) finds them; the emails are for commits that carry no login.
  Two emails are the same person only because one entry lists them.
- `from` is the first day at a company and `until` the first day after it, so consecutive employers share a date. An employer
  without dates is always true. `Independent` marks a period with no employer.
- The dashboard shows the employer today. Each contributor in `data.json` also carries a `history` of the periods,
  with the page's company names, so the dates can be used when counting activity by company.
- An entry beats the email, sign-off, org and profile signals; a `login_overrides` entry still beats it.
