# Roadmap

The work is grouped into four phases. Items within a phase are listed in a suggested order and can be reprioritized as needs change. ✅ marks what is done.

## Where we are

**Collects** commits, PRs, issues and comments for the DSX OS repos in `config/repos.yml`, whichever GitHub org they live in.
59 repos are enabled. Four are left out on purpose because their outside communities would swamp the picture: kubevirt,
kata-containers, ovn-kubernetes and our fork of ovn-kubernetes. Runs locally and publishes to GitHub Pages every night.

**Attributes** people to companies, with a recorded basis for each (see [affiliation](affiliation.md)). Coverage is 42.6%
of 6,490 contributors; the 3,723 unaffiliated hold about 7% of contributions (14 December 2026).

**Shows**, in four sections:

- **Overview**: the date window and repository scope (also pinned under the top bar) and headline cards, with the NVIDIA / external / unaffiliated split for contributions, merged PRs and contributors, and the typical first reply to External PRs
- **Activity**: running total, per month, and active contributors (new vs returning, with monthly retention)
- **Health**: bus factor, elephant factor, active-contributor momentum, new contributors, and how concentrated the work is (the top X% of contributions or contributors, with the NVIDIA / external / unaffiliated split and named companies); a PR handling view shows how quickly PRs are answered and the open PRs by age
- **Contributions**: one card read four ways: by contributor (tiers and a filterable table), by company (contributing companies with drilldown, and a company-by-month heatmap), by repository (contributors, bus factor and elephant factor per repository, with a roll-up per group) and by country (a table or a world map)

Contributions are defined in [metrics](metrics.md).

## Phase 1: Live and trustworthy

- ✅ **Live publishing**: Pages published, nightly schedule, failure alerts (email and Slack), rate-limit handling, `pulse.json` and `pulse.svg`, merged PRs as the headline, external share three ways, contributor tiers
- ✅ **Repo coverage**: enable the DSX OS repos in `config/repos.yml` (59 of them) and time full runs
- ✅ **Affiliation sources**: beyond email, dated
  affiliations (`from` / `until`) for people who changed employer, org membership, profile email and `login_overrides`
- **Profile lookups**: keep them running when the repos were collected less than 24 hours ago (today a manual run inside that window
  skips them, which stalled the lookups after the repos were added)
- **Unidentified contributors**: map the remaining ones; normalise profile company names (`company_aliases`)
- **Acquisitions rule**: acquisitions as a dated rule (for example Run:ai to NVIDIA from the acquisition date), instead of one login override at a time
- ✅ **Affiliation by pull request**: anyone adds a line to `config/affiliations.yml` through GitHub's editor and a maintainer reviews it
  (see [affiliation](affiliation.md#declaring-your-affiliation)), linked from the page and the docs; replaces the earlier request form and bot
- **First-PR bot**: asks new contributors for their affiliation when they first contribute (the agreed step 2), and points them at the
  pull request route
- **Agent access**: the published data for AI agents, in three steps (Read, Look up, Ask), tracked in [#112](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/112). Read is done (`llms.txt`, `pulse.md`, [schema](schema.md)); see [agents](agents.md)
- ✅ **Incremental collection**: see [architecture](architecture.md#incremental-collection-and-the-cache-rules); refreshes stay fast and inside rate limits

## Phase 2: Trends and growth signals

- ✅ **Date window**: presets and start/end dates, applied to the whole dashboard and kept in the URL
- ✅ **Repository groups**: a Group filter and a roll-up per group in the By repository view, using the DSX stack layers
- **Draggable window**: set the dates by dragging on the Activity chart (the trend by kind of contribution already exists there)
- ✅ **New vs returning**: first-time contributor trend, new vs returning contributors per month in the Activity view, with a From filter to show only external contributors
- ✅ **First-timer comparison**: first-time contributors in the selected window, split NVIDIA / external / unaffiliated, compared with the previous window (the New contributors card)
- **External share trend**: weekly PRs vs external PRs, and the external share over time
- **Release-aligned view**: contributors (total and external) and first-timers per release, with the change from the previous release, using each repo's GitHub releases
- **Stars and forks**: current counts and the 30-day change as headline numbers, plus a history. GitHub only returns current counts, so store a daily snapshot (in a data branch, since CI
  artifacts expire)
- **Event annotations**: annotate the trend with events (workshops, KubeCon, GTC) from a small `config/events.json`, to show their effect
- ✅ **Page grouping**: each new measure becomes a view in the section it belongs to, and a new section needs a reason; Activity keeps its name. Done: the page is four sections in this order (Overview, Activity, Health, Contributions); Contributors, Companies, Repositories and Countries are the four views of one Contributions card, each with a headline count; every view has a URL (`?contributions=`, `?health=`) and a link into a hidden view opens it; the Overview cards link into the views and one gives the External first reply; the scope is one card and a line pinned under the top bar; View choices are drawn as tabs; a "?" by each section title opens the definitions; and the rule is in [architecture](architecture.md#what-the-dashboard-shows)

## Phase 3: Health and the contributor funnel

- **Contribution ladder**: how many people are at each step from a first contribution to a maintainer: first-time, returning
  (2+ contributions in 90 days), repeat merged PR, and maintainer. Shows where people stop and which step needs attention.
  The maintainer step has no good signal yet: `author_association` is stored on PRs, but reads MEMBER for every NVIDIA
  employee, so it is only a fair proxy for external people (COLLABORATOR or OWNER). Episodic vs regular contributors can
  share the same view
- **Open work health**
  - ✅ **Age bands**: open PRs by age (under 7 days, 7 to 30, 30 to 90, over 90), split NVIDIA / external / unaffiliated, with the oldest open external PRs listed (see [metrics](metrics.md#pr-handling)). Issues are not covered yet
  - ✅ **First response**: time to the first comment on a PR from someone other than the author. Issues are not covered yet
  - ✅ **Open PR age**: two rows under the age bands (the typical, median, age of the open PRs per kind of author, and the oldest) and an Overview card for External PRs (see [metrics](metrics.md#pr-handling)). The mean is left out: a few stuck PRs make it misleading
  - **Time to close**: needs `closed_at` stored for PRs and issues
- ✅ **Contributors by country**: from the profile location, read into a country by `config/locations.yml` (see
  [metrics](metrics.md#countries)). Free text, so a share does not resolve and is shown as Unknown. Aggregates only; no person's location on the page
- **Goal tracking**: against the current DSX OS targets for external merged PRs, contributing companies and workshop PR
  turnaround. The targets come from the program owners and are set in config, not in code. A fixed-target share such as
  "answered within 2 days" belongs here, once there is a target to measure it against
- **Closed by whom**: store `closed_at` and who closed each PR (one call per closed-unmerged PR, spread over a few nightly runs). Splits "closed unmerged, no reply" into closed by the author (superseded, withdrawn) and closed by someone else, which today cannot tell a serious problem from none, and gives time to close
- **Response trend**: how first-reply time and the share with no response change over time, External against NVIDIA, as quarterly or rolling three-month points (External has only 10 to 30 PRs a month, so monthly points are noisy). Points with too few PRs are left out, and the last weeks are held back, since their unanswered PRs are not yet counted. A third view in the Health card
- ✅ **PR handling**: time to first response and time to merge, external vs internal PRs, and the share merged (see [metrics](metrics.md#pr-handling))
- ✅ **Health factors**: bus factor, elephant factor, active-contributor momentum, new vs returning and monthly retention (see
  [metrics](metrics.md#health))
- ✅ **Concentration view**: how concentrated the work is, the top X% of contributions (or contributors) and who they are
- **External retention**: retention for first-time *external* contributors only (the monthly retention today covers everyone)
- ✅ **New contributors card**: first-time contributors in the window, with their first day and repository (merged status is not shown)
- **Review latency**: time to the first formal review (an approval or change request, which needs the reviews API). The PR handling view already uses the first comment as the first reply, and the time to merge
- **Issue health**: issues opened vs closed per month, and the share closed
- **Company pages**: per-company pages and a company-by-repo heatmap
- **Review approvals**: a contribution type; distinct threads engaged as a less volume-biased measure

## Phase 4: Beyond GitHub (optional)

- **Community channels**: Slack or community channel activity per area, similar to Dynamo's SIG activity
- **Events calendar**: events and releases calendar, slide decks, and an updates feed
- **Embeddable cards**: embeddable badges or cards for READMEs and slides

## Risks

- **Attribution accuracy**: limits every company number: coverage is 42.6% of contributors across the 59 repos (the unaffiliated
  hold about 7% of contributions, so attributing them could move any one company's share by at most 7 points). The affiliations file and the pull request route
  are the durable fix
- **Run time**: profile lookups are capped per run, so after adding repos the unaffiliated count falls over several runs;
  runs recently took 10 to 40 minutes
- **Metric skew**: raw comment counts reward heavy reviewers (see [metrics](metrics.md))
- **Public comment text**: not stored today; a future Activity panel needs a decision on that
