# Company affiliation

DevStats names a company only when the evidence is firm. Each contributor gets a company **and the signal that decided it**
(shown when you hover a company in the contributor table). Signals, strongest first (configured in `config/affiliations.yml`):

1. `manual`: the person declared themselves, with a pull request that adds a `login_overrides` line
2. `dated`: the person declared their employers over time, under `dated_affiliations` ([employers over time](#employers-over-time)); today's employer is used
3. `email`: the author email's domain is in `email_domains` (`nvidia.com` is NVIDIA, `redhat.com` is Red Hat); a host under a mapped domain counts (`a.colossus.nvidia.com` is NVIDIA) and an exact entry beats its parent; the most recent mapped email wins, so job changes are handled. NVIDIA is named only by `nvidia.com` and `run.ai` (Run:ai, which NVIDIA owns)
4. `signoff`: the same for a `Signed-off-by:` (DCO) trailer, which is often corporate even when the author email is a `noreply` one
5. `profile_email`: the email the person shows publicly on their GitHub profile, when its domain is in `email_domains` (`@nvidia.com` for NVIDIA, `@suse.com` for SUSE). A personal address names nobody
6. `org`: public membership of a company's own GitHub org, listed in `org_companies` (`nvidia` and `dsx-ai-factory` for NVIDIA, `redhat` and `openshift` for Red Hat, and so on). Only a public membership is visible
7. `profile`: the company the person typed in the company field of their own GitHub profile, shown as written (a leading `@` is dropped and a spelling listed in `company_aliases` is used). It names NVIDIA only when it says exactly "NVIDIA" (any case, with or without the `@`); a longer value such as "Formerly NVIDIA" or "NVIDIA-AI-IOT", or Run:ai, is ignored, and text that is not an employer (`non_companies`: "Unemployed", "Independent", "Student" and similar) is skipped. It is the weakest signal, because GitHub does not verify the field
8. otherwise `Unaffiliated / Unknown`

**Nothing else names a company.** A personal email, emails in someone's other commits
or a hand-made guess are not used: a commit made with a personal address is treated as made in a
personal capacity. This is deliberate: DevStats never infers an employer that the person has not stated or that a company address does not show.
A person with no company email on a commit, no company org membership and no company on their profile is **Unaffiliated** until they declare a company with a pull request.
The dashboard shows each person's basis, so a company that comes from profile text is labelled "company listed on their GitHub profile".

`Co-authored-by:` trailers are not used either: they name other people, so they can't be tied to a login.
PR-only contributors have no commit email, so they can only be attributed by org membership or their own pull request.

Bots, service accounts, deleted accounts and unlinked commit authors are excluded and listed on the dashboard (see [metrics](metrics.md#not-counted)).

## Declaring your affiliation

Anyone, NVIDIA or not, can say which company they work for with a **pull request that adds one line**. It is opt-in, and only the person
themselves opens it: a check rejects a line whose login is not the pull request author's, so the merged pull request is the record of
consent (it stays in git history, and the file is public).

1. Open [`config/affiliations.yml`](https://github.com/dsx-ai-factory/dsx-os-devstats/edit/main/config/affiliations.yml) in
   GitHub's editor. If you cannot push to the repository, GitHub forks it and opens the pull request for you.
2. Under `login_overrides`, add yourself, with a comment naming you:
   ```yaml
     octocat: NVIDIA  # Mona Lisa Octocat
   ```
   Capitalisation of the login does not matter. If the login already has a line, edit that one: a second line for the same
   login stops the run with an error. Use the company's spelling already in the file (`Fireworks AI`, not `Fireworks AI Inc.`).
3. Every commit needs a sign-off (see [CONTRIBUTING.md](../CONTRIBUTING.md)). Commits made in GitHub's editor are signed off
   for you only when the repository you commit to requires it. A commit made to a fork can lack the sign-off when the fork's
   setting is off. If the commit form reads "Commit changes" instead of "Sign off and commit changes", add
   `Signed-off-by: Your Name <you@example.com>` to the commit message yourself.

Changes are reviewed like any other pull request. The `DCO` check and the tests run on it, and so does a check of the lines
you add (`tools/check_affiliations.py`): each new `login_overrides` line must be the pull request author's own login, needs a
comment saying who the person is, and a company that is already in the file must be spelled the way the file spells it. Lines that were already there are not checked.
To change or withdraw your entry, open another pull request.

NVIDIA people who are not shown as NVIDIA (a private org membership, or no `@nvidia.com` commits) declare it the same way.

A company's email domain is mapped by a maintainer under `email_domains` (`example.com: Example Corp`), which covers everyone who commits with it. `data.json` lists
`unmapped_domains`, the most common non-free domains seen on unaffiliated contributors, as candidates. NVIDIA is never added this way except `nvidia.com` and `run.ai`.

## Company names

A declared company is cleaned up before it is counted: `company_aliases` maps a spelling to the name to show (`aws` and `Aws`
become `AWS`), and spellings that differ only by case, punctuation or a legal form (`Inc`, `Ltd`, `GmbH` and similar) are merged into
one company. Brand differences beyond that, such as `Lambda.ai` and `Lambda`, need an entry in `company_aliases`.

## Employers over time

A person is shown under one company for all their activity, the one the signals above give (their employer today). For older windows,
people who have since changed employer appear under their current company. An entry here records the periods in `history` in
`data.json`, but the dashboard does not read them yet.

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
- An entry beats the email, sign-off and org signals; a `login_overrides` entry still beats it. Only the person themselves adds one.
