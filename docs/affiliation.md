# Company affiliation

DevStats names a company only when the evidence is firm. Each contributor gets a company from the first signal that applies, strongest first
(configured in `config/affiliations.yml`). The signal is kept in `data.json` as `source`. The dashboard shows it only in the **Check or fix your affiliation** box at the bottom, not in its tables:

```mermaid
flowchart LR
    A["1 Own PR"] --> B["2 Commit email"] --> C["3 Sign-off email"] --> D["4 Profile email"] --> E["5 GitHub org"] --> F["6 Profile text"] --> G["Unaffiliated"]
```

1. `manual` / `dated`: the person declared themselves with a pull request ([declaring](#declaring-your-affiliation), [employers over time](#employers-over-time))
2. `email`: the author email's domain is mapped to a company in `email_domains` (`nvidia.com` is NVIDIA, `redhat.com` is Red Hat; a subdomain counts); the most recent mapped email wins
3. `signoff`: the same for a `Signed-off-by:` (DCO) trailer
4. `profile_email`: the same for the email the person shows publicly on their GitHub profile. Only its domain is mapped, and the address itself is not published
5. `org`: public membership of a company's own GitHub org, listed in `org_companies` (`nvidia` and `dsx-ai-factory` for NVIDIA, `redhat` for Red Hat)
6. `profile`: the company typed in the company field of their GitHub profile, never NVIDIA (text that names NVIDIA is skipped). Text that is not an employer ("Unemployed", "Independent") is skipped too. It is the weakest signal, because GitHub does not verify the field

Signals 2 and 3 read the commits on a repository's default branch and, for a PR that was not merged (open, or closed without merging), the PR's own commits, which never reach the default branch. Only the PR author's commits are read. They count as evidence for the company, never as contributions.

NVIDIA is named only by an `nvidia.com` email, **public** membership of the `nvidia` or `dsx-ai-factory` GitHub org, or a person's own pull request. Private membership does not count, because the nightly run cannot see it. Neither does `NVIDIA-dev`, a profile that says "NVIDIA", or a `run.ai` email.

To make your membership public, open the org's People page (`github.com/orgs/nvidia/people` or `github.com/orgs/dsx-ai-factory/people`), find yourself, and change the visibility from Private to Public. The next nightly run then shows you as NVIDIA, unless a stronger signal names another company: your own pull request, or a commit, sign-off or profile email that maps to one.
Run:ai is a company of its own here: someone who types "Run:ai" on their profile shows as Run:ai until they join the NVIDIA GitHub org (public membership), and the next nightly run then shows them as NVIDIA.

**Nothing else names a company.** A personal email, emails the person used in commits outside the tracked repositories (not even collected), or a hand-made guess are not used. Everyone
else is **Unaffiliated** until they declare a company with a pull request. `Co-authored-by:` trailers are not used either: they name
other people, so they can't be tied to a login.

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
3. Sign off your commit (see [CONTRIBUTING.md](../CONTRIBUTING.md)).
4. In the pull request form, fill in the **Affiliation change** section and tick the consent box. The pull request is the record that you agreed.

Changes are reviewed like any other pull request. The `DCO` check and the tests run on it, and so does a check of the lines
you add (`tools/check_affiliations.py`): each new `login_overrides` line must be the pull request author's own login, needs a
comment saying who the person is, and a company that is already in the file must be spelled the way the file spells it.
To change or withdraw your entry, open another pull request.

## Mapping a company domain

A company's email domain is mapped under `email_domains` (`example.com: Example Corp`), which covers everyone who commits with it, signs off with it or shows it on their profile. The signals are tried in order (a declaration of their own, which can also say they have no employer, then commit email, sign-off email and profile email), and the first one that decides wins; among commit emails the most recent mapped address wins. `data.json` lists
`unmapped_domains`, the most common non-free domains seen on unaffiliated contributors, as candidates. NVIDIA is never added this way except `nvidia.com`.

Anyone can propose a domain, for example someone who works with a partner. It is a pull request that adds one line, reviewed like any other, and it does not need the people it covers to do anything:

1. Open [`config/affiliations.yml`](https://github.com/dsx-ai-factory/dsx-os-devstats/edit/main/config/affiliations.yml) in GitHub's editor.
2. Under `email_domains`, add `partner.com: Partner` with the company's own domain. Use the company's spelling already in the file (`Fireworks AI`, not `Fireworks AI Inc.`). Map only a domain that tells an employee from anyone else: not a personal, university-alumni or shared domain, not a free mail service, and not one the company also gives to customers, partners or AI coding tools (`bloomberg.net` goes to Terminal customers, and agents commit and sign off as `cursoragent@cursor.com` or `noreply@openai.com`).
3. Sign off your commit (see [CONTRIBUTING.md](../CONTRIBUTING.md)) and fill in the **Company email domain** section of the pull request form.

The people it covers show under the company from the next nightly run, unless a stronger signal decides otherwise, for example their own declaration for another company.

## Checking a login

Anyone can check why a login shows the company it does. Open the **Check or fix your affiliation** box at the bottom of the dashboard (or a link ending in `?login=octocat`): it shows the company, the signal that decided it, and, for someone with no company, the ways to get one. The dates and filters do not apply, and the tables do not show the signal.

To check several logins at once, or offline, save the dashboard's `/data.json` and run:

```
python3 tools/why.py octocat other-login --data data.json
```

## Company names

A declared company is cleaned up before it is counted: `company_aliases` maps a spelling to the name to show (`aws` and `Aws`
become `AWS`), and spellings that differ only by case, punctuation or a legal form (`Inc`, `Ltd`, `GmbH` and similar) are merged into
one company. Brand differences beyond that, such as `Lambda.ai` and `Lambda`, need an entry in `company_aliases`.

## Employers over time

A person is shown under one company for all their activity, the one the signals above give (their employer today). Someone who
changed employer can list their dated employers under `dated_affiliations`; today's employer is used, and the periods are kept in
`history` in `data.json`. The dashboard does not read the periods yet.

```yaml
dated_affiliations:
  alice:
    emails: [alice@old.com, alice@new.com]   # for commits that carry no login
    employers:
      - {company: Intel, until: 2023-03-01}  # until: the first day after the employer
      - {company: NVIDIA, from: 2023-03-01}  # from: the first day at the employer
```

One entry per person, found by the GitHub login (the key); only the person themselves adds it. An employer without dates is always
true, and `Independent` marks a period with no employer. An entry beats the other signals, including when today's period is `Independent` (the person says they have no employer, so a commit email does not override it). It leaves the other signals to decide only when no period covers today and no employer has started yet. A `login_overrides` entry beats it.

## Leaving the dashboard

Anyone can ask to be left out entirely. The same pull request rule applies: add your own GitHub login under `opt_out` in
[`config/affiliations.yml`](https://github.com/dsx-ai-factory/dsx-os-devstats/edit/main/config/affiliations.yml), and sign off your commit.

```yaml
opt_out:
  - octocat
```

From the next nightly run your login is not read at all, so nothing of yours is counted or shown: no row in any table, tier,
company view, map or search, no contribution in any total, chart, bus factor or elephant factor, and none of your pull requests
in the lists. `data.json`, `pulse.json` and the summary card never carry your name. The dashboard says only how many people
opted out who have activity in the collected data. The request is permanent: later activity from the same login is ignored too.

- **Prefer not to open a pull request?** Open an issue from your own account asking to be left out. A maintainer adds the
  line and labels the pull request `opt-out-on-request`, which lets the check accept a login that is not the author's.
- **The file is public.** The pull request or issue and the line in `opt_out` name your login for as long as the repository
  exists. That is the only place the name stays. To remove your login from the file later, open a pull request, but your
  activity would then appear again from the next run.
- **Your other entries.** Remove any `login_overrides` or `dated_affiliations` entry of yours in the same pull request: a check
  rejects an opted-out login that is still named there, so the file does not keep your name or emails. A later pull request that
  declares an affiliation for an opted-out login is rejected the same way.
- **What is not removed.** Commits whose author GitHub could not link to a login are matched by email, not by login, so
  they are not covered. Comments others made on your pull requests, and what others did, are still counted as theirs. The
  public GitHub history of the repositories is not ours to change. The raw records in the Actions cache still hold your activity:
  they are not published and are left out of the dashboard files, but GitHub does not treat the cache as private (for
  example, a pull request from a fork can read the base branch's caches).
