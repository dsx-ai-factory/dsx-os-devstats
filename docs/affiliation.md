# Company affiliation

Each contributor gets a company **and the signal that decided it** (shown as "Basis" in the dashboard, with an overall
"affiliation known" coverage figure). Signals, strongest first (configured in `config/affiliations.yml`):

1. `manual`: `login_overrides`, a hand-curated fix for a specific GitHub login
2. `email`: author email domain (`email_domains`, e.g. `suse.com` -> SUSE); the most recent mapped email wins, so job changes are handled
3. `signoff`: domain of a `Signed-off-by:` (DCO) trailer, which is often corporate even when the author email is a `noreply` one
4. `event_email`: emails the user authored in their other public pushes (GitHub public events API, recent activity only)
5. `org`: public GitHub org membership (`org_companies`, e.g. `Rancher` -> SUSE)
6. `profile`: the free-text company field on their GitHub profile, cleaned up as described under [Company names](#company-names)
7. otherwise `Unaffiliated / Unknown`

`Co-authored-by:` trailers are intentionally not used: they name other people, so they can't be tied to a login.
PR-only contributors have no commit email, so they can only be attributed by signals 4-6 or the manual mapping.

Bots, service accounts and deleted accounts are excluded and listed on the dashboard (see [metrics](metrics.md#not-counted)).

## Company names

Profile text is free text, so it is cleaned up before it becomes a company:

- **Not an employer:** text matching `non_companies` ("Unemployed", "Independent Consultant", "Available for Hire", "Formerly @x") is ignored, so the person is Unaffiliated unless another signal names a company. The list is regular expressions, case-insensitive.
- **Known brands:** `company_aliases` maps a spelling to the name to show (`aws` and `Aws` become `AWS`, `vmware` becomes `VMware`).
- **Other variants:** spellings that differ only by case, punctuation or a legal form (`Inc`, `Ltd`, `Limited`, `Corp`, `GmbH` and similar) are merged into one company. The name shown is the one the config uses, else the most common spelling.

This applies to every signal's company name, not only the profile, so "Red Hat" from an email domain and "Red Hat Inc." from a profile are one company. Brand differences that go beyond that, such as `Lambda.ai` and `Lambda` or `Mistral` and `Mistral AI`, need an entry in `company_aliases`.

A profile company is still the person's own words. Most external companies on the dashboard have a single contributor and a company taken from a profile, so treat the company count as an upper bound.

## Improving accuracy

`aggregate.py` prints `unmapped_domains`: non-free email domains seen on unaffiliated contributors. Review them and add
the ones you recognise to `email_domains`. Use `login_overrides` for individuals the signals miss. Changes to the
config are made via MR.
