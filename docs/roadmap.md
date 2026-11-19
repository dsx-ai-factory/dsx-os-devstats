# Roadmap

The work is grouped into four phases. Items within a phase are listed in a suggested order and can be reprioritized as needs change. ✅ marks what is done.

## Where we are

**Collects** commits, PRs, issues and comments for the DSX OS repos in `config/repos.yml`, whichever GitHub org they live in.
56 repos are enabled. Four are left out on purpose because their outside communities would swamp the picture: kubevirt,
kata-containers, ovn-kubernetes and our fork of ovn-kubernetes. Runs locally and publishes to GitHub Pages every night.

**Attributes** people to companies, with a recorded basis for each (see [affiliation](affiliation.md)). Coverage is 56.7%
of 3,216 contributors; the 1,391 unaffiliated hold under 4% of contributions.

**Shows**, in six sections:

- **Overview**: the date window and headline cards, with the NVIDIA / external / unaffiliated split for contributions, merged PRs and contributors
- **Activity**: running total, per month, and active contributors (new vs returning, with monthly retention)
- **Contributors**: contributor tiers and a filterable contributor table
- **Companies**: contributing companies with drilldown, and a company-by-month heatmap
- **Repositories**: contributors per repository, with bus factor and elephant factor
- **Community health**: bus factor, elephant factor, active-contributor momentum, new contributors, and how concentrated the work is (the top X% of contributions or contributors, with the NVIDIA / external / unaffiliated split and named companies)

Contributions are defined in [metrics](metrics.md).

## Phase 1: Live and trustworthy

- ✅ Pages published, nightly schedule, failure alerts (email and Slack), rate-limit handling, `pulse.json` and `pulse.svg`, merged PRs as the headline, external share three ways, contributor tiers
- ✅ Enable the DSX OS repos in `config/repos.yml` (56 of them) and time full runs
- ✅ Affiliation sources beyond email: all ten `cncf/gitdm` `developers_affiliations` files (pinned to a commit), dated
  affiliations (`from` / `until`) for people who changed employer, org membership, profile email and `login_overrides`
- Keep profile lookups running when the repos were collected less than 24 hours ago (today a manual run inside that window
  skips them, which stalled the lookups after the repos were added)
- Map the remaining unidentified contributors; normalise profile company names (`company_aliases`)
- Acquisitions as a dated rule (for example Run:ai to NVIDIA from the acquisition date), instead of one login override at a time
- First-PR bot that asks new contributors for their affiliation (the agreed step 2); the self-declared file side exists as
  `config/affiliations.yml`
- Contributor opt-out: a list in config of people who ask not to be shown by name
- ✅ incremental collection (see [architecture](architecture.md#incremental-collection-and-the-cache-rules)), so refreshes stay fast and inside rate limits

## Phase 2: Trends and growth signals

- ✅ date window with presets and start/end dates, applied to the whole dashboard and kept in the URL
- **Repository groups**: a Group filter and a roll-up per group on the Repositories section, using the DSX stack layers from
  `dsx-docs/data/dsx-stack-taxonomy.json`. Open decisions: whether to add `ai-dynamo/dynamo`, `snapshot` and `modelexpress`,
  which group the 18 tracked repos the taxonomy does not list belong to (mostly GPU Operator sub-components), and whether the
  taxonomy is copied into this repo or fetched at build time
- A draggable window on the Activity chart to set the dates (the trend by kind of contribution already exists there)
- ✅ First-time contributor trend: new vs returning contributors per month in the Activity view, with a From filter to show only external contributors
- ✅ First-time contributors in the selected window, split NVIDIA / external / unaffiliated, compared with the previous window (the New contributors card)
- Weekly PRs vs external PRs, and the external share over time
- **Release-aligned view**: contributors (total and external) and first-timers per release, with the change from the previous release, using each repo's GitHub releases
- Stars and forks: current counts and the 30-day change as headline numbers, plus a history. GitHub only returns current counts, so store a daily snapshot (in a data branch, since CI
  artifacts expire)
- Annotate the trend with events (workshops, KubeCon, GTC) from a small `config/events.json`, to show their effect

## Phase 3: Health and the contributor funnel

- **Contribution ladder**: how many people are at each step from a first contribution to a maintainer: first-time, returning
  (2+ contributions in 90 days), repeat merged PR, and maintainer. Shows where people stop and which step needs attention.
  The maintainer step has no good signal yet: `author_association` is stored on PRs, but reads MEMBER for every NVIDIA
  employee, so it is only a fair proxy for external people (COLLABORATOR or OWNER). Episodic vs regular contributors can
  share the same view
- **Open work health**: open PRs and issues by age band (under 7 days, 7 to 30, 30 to 90, over 90), split NVIDIA / external,
  the oldest open external PRs, and time to first response from the first comment by someone other than the author (comment
  times are already stored). "Open" is a snapshot at collection time, so there is no history of the backlog. Time to close
  needs `closed_at` on PRs and issues, which the collector does not store yet; the weekly full refresh would backfill it
- **Contributors by country**: from the profile location (not stored today, so profiles are refetched once). Free text, so
  a share will not resolve and is shown as unknown. Aggregates only; no person's location on the page
- **Goal tracking** against the current DSX OS targets for external merged PRs, contributing companies and workshop PR
  turnaround. The targets come from the program owners and are set in config, not in code
- Responsiveness: time to first response and time to merge, external vs internal PRs, and external merge rate
- ✅ bus factor, elephant factor, active-contributor momentum, new vs returning and monthly retention (see
  [metrics](metrics.md#community-health))
- ✅ How concentrated the work is: the top X% of contributions (or contributors) and who they are
- Retention for first-time *external* contributors only (the monthly retention today covers everyone)
- ✅ New contributors card: first-time contributors in the window, with their first day and repository (merged status is not shown)
- **Review latency**: time to first review and time to merge, split NVIDIA vs external
- **Issue health**: issues opened vs closed per month, and the share closed
- Per-company pages and a company-by-repo heatmap
- Review approvals as a contribution type; distinct threads engaged as a less volume-biased measure

## Phase 4: Beyond GitHub (optional)

- Slack or community channel activity per area, similar to Dynamo's SIG activity
- Events and releases calendar, slide decks, and an updates feed
- Embeddable badges or cards for READMEs and slides

## Risks

- **Attribution accuracy** limits every company number: coverage is 56.7% of contributors across the 56 repos (the unaffiliated
  hold under 4% of contributions, so the NVIDIA and external shares move little). The affiliations file and bot are the
  durable fix
- **Run time**: profile lookups are capped per run, so after adding repos the unaffiliated count falls over several runs;
  runs recently took 10 to 40 minutes
- **Metric skew**: raw comment counts reward heavy reviewers (see [metrics](metrics.md))
- **Public comment text** is not stored today; a future Activity panel needs a decision on that
