# Roadmap (draft)

Status: proposal for discussion. Order within a phase is a suggestion, not a commitment.

## Where we are

Collects commits, PRs, issues and comments for the DSX OS repos listed in `config/repos.yml` (whichever GitHub org they
live in); attributes people to companies with a recorded basis; shows repos, contributing companies (with drilldown), a
company-by-month heatmap, an Activity panel (running total, per month, active contributors new vs returning with monthly retention), a Community
health panel (bus factor, elephant factor, active-contributor momentum, new contributors) and a contributor table; defines contributions in [metrics](metrics.md). Runs
locally and publishes to GitHub Pages every night. Three repos are enabled so far (`community`, `nvkr`, `NVIDIA/aicr`);
the rest of the DSX OS list in `config/repos.yml` is commented out until a full run has been timed.

## What we learned from ai-dynamo.org

The Dynamo community hub (<https://ai-dynamo.org/>) is a static page fed by small JSON files that a scheduled job
refreshes (`hub/data/pulse.json`, `events.json`, `releases.json`, each stamped with an `updated` time). It is the same
architecture as this repo. What it tracks, and what we can borrow:

| Dynamo hub | Idea for us |
|---|---|
| Contributors **per release**, split total vs external (v1.4.0: 125/45, v1.5.0: 123/40, v1.6.0: 148/58) | Release-aligned contributor cohorts for repos that cut releases |
| **First-time contributors** per release and per week, with "up from 23 in v1.5.0" | New-contributor trend; the strongest growth signal |
| **PRs per week vs external PRs per week** over 12 weeks | Weekly trend with external share |
| All-time contributors (480, of which 308 external), stars, 30-day star delta, forks | Headline totals and star history |
| SIG activity from Slack (messages and people per SIG, last 7 days) | Engagement outside GitHub (optional) |
| Release calendar, upcoming events, slide decks, update feed | A "hub" around the stats (optional) |

Things we do that the Dynamo page does not show: company-level attribution, the basis for each attribution, and an
explicit definition of a contribution. We could not see how Dynamo defines "external" or attributes companies, and the
page's "Dashboards" section was empty in what we fetched, so there may be more behind it.

## Phase 1: Live and trustworthy

- ✅ Pages published, nightly schedule, failure alerts (email and Slack), rate-limit handling, `pulse.json` and `pulse.svg`, merged PRs as the headline, external share three ways, contributor tiers
- Enable the remaining DSX OS repos in `config/repos.yml` and time a full run
- Map the remaining unmapped email domains and unidentified contributors; normalise profile company names (`company_aliases`)
- Self-declared `developers_affiliations`-style file and a first-PR bot (the agreed step 2)
- ✅ incremental collection (see [architecture](architecture.md#incremental-collection-and-the-cache-rules)), so refreshes stay fast and inside rate limits

## Phase 2: Trends and growth signals (Dynamo parity)

- ✅ date window with presets and start/end dates, applied to the whole dashboard and kept in the URL
- A draggable sliding window and a trend graph of PRs, issues and comments
- ✅ new vs returning contributors per month (all contributors)
- ✅ First-time contributors in the selected window, split NVIDIA / external / unaffiliated, compared with the previous window (the New contributors card)
- **First-time contributor trend**: new *external* contributors per week/month as a chart. Needs no extra API calls. Caveat: "first seen" is limited by the collection start date
- Weekly PRs vs external PRs, and the external share over time
- **Release-aligned view**: contributors and first-timers per release using each repo's GitHub releases
- Star and fork history: GitHub only returns current counts, so store a daily snapshot (in a data branch, since CI
  artifacts expire)
- Annotate the trend with events (workshops, KubeCon, GTC) from a small `config/events.json`, to show their effect

## Phase 3: Health and the contributor funnel

- **Contribution ladder**: first-time, returning (2+ contributions in 90 days), repeat merged PR, maintainer, mapped to
  the Engage / Enable / Build / Land / Grow stages in the DSX OS strategy
- **Goal tracking** against the strategy targets (50 external merged PRs, 15 contributing companies over 6 months,
  70% of workshop PRs merged within 30 days). Confirm these against the strategy repo before wiring them in
- Responsiveness: time to first response and time to merge, external vs internal PRs, and external merge rate
- ✅ bus factor, elephant factor, active-contributor momentum, new vs returning and monthly retention (see
  [metrics](metrics.md#community-health))
- Retention for first-time *external* contributors only (the monthly retention today covers everyone)
- ✅ New contributors card: first-time contributors in the window, with their first day and repository (merged status is not shown)
- **Review latency**: time to first review and time to merge, split NVIDIA vs external
- **Issue health**: issues opened vs closed per month, and the share closed
- Per-company pages and a company-by-repo heatmap
- Review approvals as a contribution type; distinct threads engaged as a less volume-biased measure

## Phase 4: Beyond GitHub (optional)

- Slack or community channel activity per area, similar to Dynamo's SIG activity
- Events and releases calendar, and an updates feed
- Embeddable badges or cards for READMEs and slides

## Risks

- **Attribution accuracy** limits every company number: coverage is 87% on the 3 repos enabled. The
  affiliations file and bot are the durable fix
- **Run time**: a full run over all repos has not been timed (3 repos take about 12 minutes cold)
- **Metric skew**: raw comment counts reward heavy reviewers (see [metrics](metrics.md))
- **Public comment text** is not stored today; a future Activity panel needs a decision on that
